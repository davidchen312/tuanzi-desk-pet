"""原版六伙伴 macOS 版（小绿 / 大虎 / 小耄 / 小雪 / 小橘 / 小紫）。

v2.8.18：把 Windows 原版伙伴的造型、数值与存档结构原样搬到 Mac，
窗口层改用 PyQt6（透明无边框 + 逐像素 alpha 遮罩 + 拖动 + 右键菜单）。
由团子桌宠主程序以 `--orig-partner <skin>` 启动，或单独运行：

    python3 orig_partners/qt_app.py --skin xiaolv

存档路径与 Win 端同构：DATA_DIR/partners/{APP_ID}/state.json，
与 Qt 内置伙伴的 partners/{skin}.json + roster.json 互不干扰。
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import math
import os
import random
import sys
import time
from pathlib import Path

# 必须在 import config / sprites 之前确定皮肤（sprites.C 在导入时绑定调色板）
def _resolve_startup_skin() -> str:
    argv = sys.argv[1:]
    for key in ("--skin", "--orig-partner"):
        if key in argv:
            i = argv.index(key)
            if i + 1 < len(argv):
                return argv[i + 1].strip().lower()
    for arg in argv:
        if arg.startswith("--skin="):
            return arg.split("=", 1)[1].strip().lower()
    return (os.environ.get("TUANZI_ORIG_PARTNER")
            or os.environ.get("PARTNER_SKIN") or "xiaolv").strip().lower()


os.environ["PARTNER_SKIN"] = _resolve_startup_skin()

from PyQt6.QtCore import QPoint, Qt, QTimer  # noqa: E402
from PyQt6.QtGui import QAction, QCursor, QFont, QImage, QPainter, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel, QMenu, QWidget  # noqa: E402

_ORIG_DIR = Path(__file__).resolve().parent
for _p in (str(_ORIG_DIR.parent), str(_ORIG_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from orig_partners import config, sprites, state as state_module  # noqa: E402
except ImportError:  # 直接运行脚本时
    import config, sprites, state as state_module  # noqa: E402

SCALE = 0.55
FRAME_MS = 33


def _rgba_to_qimage(rgba) -> QImage:
    rgba = rgba.convert("RGBA")
    return QImage(rgba.tobytes("raw", "RGBA"), rgba.width, rgba.height,
                  rgba.width * 4, QImage.Format.Format_RGBA8888).copy()


def _mac_set_ignores_mouse(widget, ignore: bool) -> bool:
    """v2.8.20：macOS 原生透明区域点击穿透（与主猫同方案）。

    Qt 6.12 在 macOS 上「WA_TranslucentBackground + setMask(QBitmap)」会把
    paintEvent 的内容整块裁成透明，因此改用 RGBA alpha 显示造型 + NSWindow
    的 setIgnoresMouseEvents 穿透空白区域。
    """
    if sys.platform != "darwin":
        return False
    try:
        lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        lib.objc_msgSend.restype = ctypes.c_void_p
        lib.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        sel_window = lib.sel_registerName(b"window")
        view = int(widget.winId())
        nswin = int(lib.objc_msgSend(view, sel_window) or 0) if view else 0
        if not nswin:
            return False
        lib.objc_msgSend.restype = None
        lib.objc_msgSend.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
        lib.objc_msgSend(nswin, lib.sel_registerName(b"setIgnoresMouseEvents:"),
                         bool(ignore))
        return True
    except Exception:
        return False


class _Pickup(QWidget):
    """桌面上的金币 / 能量星，靠近伙伴或点一下即可收集。"""

    def __init__(self, parent, img, x: int, y: int):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.parent_pet = parent
        self.pix = QPixmap.fromImage(_rgba_to_qimage(img))
        self.setFixedSize(self.pix.size())
        self.move(x, y)
        self.show()

    def paintEvent(self, _ev):
        QPainter(self).drawPixmap(0, 0, self.pix)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.parent_pet._collect(self)
            ev.accept()


class _Bubble(QLabel):
    """伙伴头顶气泡（独立无边框窗，不参与 alpha 遮罩）。"""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setFont(QFont("PingFang SC", 12))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.hide()

    def show_text(self, text: str, anchor: QPoint):
        if not text:
            return
        self.setText(text)
        fm = self.fontMetrics()
        lines = max(1, min(3, (len(text) + 11) // 12))
        w = min(230, max(84, fm.horizontalAdvance(text[:12]) + 28))
        h = lines * (fm.height() + 2) + 16
        self.setFixedSize(w, h)
        self.setStyleSheet(
            "QLabel { background: rgba(255,255,255,235); color: #3b3130;"
            " border: 1px solid rgba(120,100,95,120); border-radius: 10px;"
            " padding: 5px 8px; }")
        self.move(anchor.x() + 6, max(4, anchor.y() - h - 6))
        self.show()
        self.raise_()


class OriginalPartnerWindow(QWidget):
    """一只原版伙伴的 PyQt6 桌面窗口。"""

    def __init__(self, skin: str, keep_alive: bool = False):
        super().__init__()
        self.skin = skin
        self.keep_alive = keep_alive
        self.state = state_module.PetState.load()
        self.rng = random.Random(time.time_ns() ^ hash(skin))
        self.w = max(1, int(round(config.BASE_W * SCALE)))
        self.h = max(1, int(round(config.BASE_H * SCALE)))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.Tool
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setMouseTracking(True)
        self.setFixedSize(self.w, self.h)

        self.t = 0.0
        self.mode = "sleep" if self.state.sleeping else "idle"
        self.facing = 1
        self.bob = 0.0
        self.squash = 0.0
        self.leg = 0.0
        self.tail = 0.0
        self.arm = 0.0
        self.gun = 0.0
        self.recoil = 0.0
        self.action_t = 0.0
        self.blink = 0.0
        self.next_blink = self.rng.uniform(config.BLINK_MIN, config.BLINK_MAX)
        self.next_walk = self.rng.uniform(6.0, 14.0)
        self.walk_left = 0.0
        self.particles = []
        self.pickups = []
        self.bubble = _Bubble()
        self.bubble_until = 0.0
        self.pix = QPixmap()
        self._rgba = None
        self._ignoring_mouse = None
        self._press = None
        self._press_pos = None
        self._moved = False
        self._menu_open = False
        self._last_tick = time.time()
        self._last_save = time.time()
        self._closing = False

        self._place()
        self._write_pid()
        self._spawn_pickups()
        self._say(random.choice(config.LINES.get("tutorial", ["你好呀～"])))
        if self.keep_alive:
            self._arm_timer = QTimer(self)
            self._arm_timer.timeout.connect(lambda: None)
            self._arm_timer.start(60000)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(FRAME_MS)
        # v2.8.21：16ms 高频复查像素命中，鼠标移回猫身立刻恢复可交互
        self._hit_timer = QTimer(self)
        self._hit_timer.timeout.connect(self._update_click_through)
        self._hit_timer.start(16)

    # ------------------------------------------------------------ 位置 / pid
    def _place(self):
        screen = QApplication.primaryScreen().availableGeometry()
        x = self.state.window_x
        y = self.state.window_y
        if x is None or y is None:
            x = screen.right() - self.w - 24 - self.rng.randint(0, 90)
            y = screen.bottom() - self.h - 40
        else:
            x = max(screen.left(), min(x, screen.right() - self.w))
            y = max(screen.top(), min(y, screen.bottom() - self.h))
        self.move(x, y)

    def _write_pid(self):
        try:
            pf = config.pid_file()
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(str(os.getpid()), encoding="utf-8")
        except Exception:
            pass

    def _clear_pid(self):
        try:
            pf = config.pid_file()
            if pf.exists() and pf.read_text(encoding="utf-8").strip() == str(os.getpid()):
                pf.unlink()
        except Exception:
            pass

    # ------------------------------------------------------------ 气泡 / 粒子
    def _say(self, text: str, seconds: float = 3.2):
        self.bubble.show_text(text, self.pos())
        self.bubble_until = time.time() + seconds

    def _emit(self, kind: str, count: int = 5):
        for _ in range(count):
            self.particles.append({
                "kind": kind,
                "x": config.CENTER_X + self.rng.uniform(-30, 30),
                "y": config.FOOT_Y * 0.45 + self.rng.uniform(-25, 25),
                "size": self.rng.uniform(0.7, 1.2),
                "vx": self.rng.uniform(-18, 18),
                "vy": self.rng.uniform(-50, -20),
                "age": 0.0,
                "life": self.rng.uniform(0.7, 1.3),
            })

    def _spawn_pickups(self):
        missing = max(0, config.PICKUP_TOTAL - self.state.pickups_eaten)
        if not missing or not config.PICKUP_KIND:
            return
        geo = QApplication.primaryScreen().availableGeometry()
        px = self.x()
        py = self.y()
        for _ in range(min(3, missing)):
            if config.BASE_SKIN == "dahu":
                img = sprites.energy_star_rgba(34)
            else:
                img = sprites.coin_rgba(34)
            x = px + self.rng.randint(-130, self.w + 130)
            y = py + self.rng.randint(self.h // 2, self.h + 90)
            x = max(geo.left() + 4, min(x, geo.right() - 40))
            y = max(geo.top() + 4, min(y, geo.bottom() - 40))
            self.pickups.append(_Pickup(self, img, x, y))

    def _collect(self, item: _Pickup):
        if item not in self.pickups:
            return
        self.pickups.remove(item)
        item.close()
        if self.state.pickups_eaten < config.PICKUP_TOTAL:
            self.state.pickups_eaten += 1
        self.state.save()
        self._emit("star" if config.BASE_SKIN == "dahu" else "leaf", 6)
        self._say(config.PICKUP_NAME + " +1！")
        self.action_t = 0.6

    # ------------------------------------------------------------ 透明穿透
    def _alpha_hit(self, gp=None) -> bool:
        """鼠标下是否有不透明像素（猫身算，透明空白不算）。"""
        img = self._rgba
        if img is None:
            return True
        if gp is None:
            gp = QCursor.pos()
        lx, ly = gp.x() - self.x(), gp.y() - self.y()
        if lx < 0 or ly < 0 or lx >= self.w or ly >= self.h:
            return False
        px = int(round(lx / SCALE))
        py = int(round(ly / SCALE))
        for oy in (-3, 0, 3):
            for ox in (-3, 0, 3):
                x, y = px + ox, py + oy
                if 0 <= x < img.width and 0 <= y < img.height:
                    if img.getpixel((x, y))[3] > 40:
                        return True
        return False

    def _apply_ignore_mouse(self, ignore: bool):
        ignore = bool(ignore)
        if self._ignoring_mouse == ignore:
            return
        if _mac_set_ignores_mouse(self, ignore):
            self._ignoring_mouse = ignore
        else:
            self._ignoring_mouse = None

    def _update_click_through(self):
        # v2.8.21：拖动 / 菜单期间绝不切换为忽略鼠标，否则鼠标事件会被
        # NSWindow 吞掉，表现为「原版伙伴拖不动」。
        if self._press is not None or self._menu_open:
            self._apply_ignore_mouse(False)
            return
        gp = QCursor.pos()
        # 鼠标根本不在窗口矩形内时无需穿透：保持 ignore=False，
        # 这样鼠标从外部移回猫身可以立刻点击/拖动，不必等轮询恢复。
        if not self.geometry().adjusted(-2, -2, 2, 2).contains(gp):
            self._apply_ignore_mouse(False)
            return
        self._apply_ignore_mouse(not self._alpha_hit(gp))

    # ------------------------------------------------------------ 交互
    def mousePressEvent(self, ev):
        self._apply_ignore_mouse(False)
        if ev.button() == Qt.MouseButton.LeftButton:
            self._press = ev.globalPosition().toPoint()
            self._press_pos = self.pos()
            self._moved = False
            ev.accept()
        elif ev.button() == Qt.MouseButton.RightButton:
            self._open_menu(ev.globalPosition().toPoint())
            ev.accept()

    def mouseMoveEvent(self, ev):
        if self._press is not None:
            self._apply_ignore_mouse(False)
            delta = ev.globalPosition().toPoint() - self._press
            if delta.manhattanLength() > 4:
                self._moved = True
                self.move(self._press_pos + delta)
                self.bubble.move(self.x() + 6, max(4, self.y() - self.bubble.height() - 6))
            ev.accept()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self._press is not None:
            if not self._moved:
                self._pet()
            self._press = None
            ev.accept()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._pet()
            ev.accept()

    def _pet(self):
        self.state.pet()
        self.state.save()
        self._emit("heart", 5)
        self._say(random.choice(config.LINES.get("pet", ["喵～"])))
        self.action_t = 0.55
        if self.pickups:
            near = [p for p in self.pickups
                    if (p.pos() - self.pos()).manhattanLength() < 190]
            if near:
                self._collect(self.rng.choice(near))

    def _feed(self):
        self.state.feed()
        self.state.save()
        self._emit("heart", 6)
        self._say(random.choice(config.LINES.get("feed", ["好好吃～"])))
        self.action_t = 0.6

    def _play(self):
        self.state.play()
        self.state.save()
        self._emit("star", 6)
        self._say(random.choice(config.LINES.get("play", ["来玩呀～"])))
        self.action_t = 0.8

    def _fire(self):
        self.recoil = 1.0
        self.action_t = 0.7
        self._emit("smoke" if config.BASE_SKIN == "dahu" else "dust", 6)
        self._say("砰！")

    def _open_menu(self, at: QPoint):
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-family: 'PingFang SC'; font-size: 12px; }")
        acts = [
            (config.MENU.get("pet", "摸摸"), self._pet),
            (config.MENU.get("feed", "喂食"), self._feed),
            (config.MENU.get("play", "陪它玩"), self._play),
            ("😴 睡觉" if not self.state.sleeping else "☀️ 起床", self._toggle_sleep),
        ]
        if config.HAS_CANNON:
            acts.append(("💥 主炮开火", self._fire))
        acts.append(("📊 状态", self._show_status))
        acts.append(("🏠 回家", self.close))
        for label, fn in acts:
            a = QAction(label, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        self._menu_open = True
        try:
            menu.exec(at)
        finally:
            self._menu_open = False

    def _toggle_sleep(self):
        if self.state.sleeping:
            self.state.wake()
            self.mode = "idle"
            self._say("醒啦～")
        else:
            self.state.sleep()
            self.mode = "sleep"
            self._say("晚安…")
        self.state.save()

    def _show_status(self):
        self._say(self.state.status_text().replace("\n", "  ·  "), 5.0)

    # ------------------------------------------------------------ 主循环
    def _on_tick(self):
        if self._closing:
            return
        now = time.time()
        dt = min(0.2, max(0.0, now - self._last_tick))
        self._last_tick = now
        self.t += dt
        self.state.advance(dt)

        if self.bubble_until and now > self.bubble_until:
            self.bubble.hide()
            self.bubble_until = 0.0
        if self.bubble_until:
            self.bubble.move(self.x() + 6,
                             max(4, self.y() - self.bubble.height() - 6))

        # 行为状态机
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink = 0.18
            self.next_blink = self.rng.uniform(config.BLINK_MIN, config.BLINK_MAX)
        self.blink = max(0.0, self.blink - dt)

        if self.state.sleeping:
            self.mode = "sleep"
            self.bob = math.sin(self.t * 1.6) * 1.2
            self.leg = 0.0
        elif self.walk_left > 0:
            self.mode = "walk"
            self.walk_left -= dt
            self.leg = math.sin(self.t * 10.0) * 0.8
            self.bob = abs(math.sin(self.t * 10.0)) * 3.0
            step = config.WALK_SPEED * SCALE * dt * self.facing
            geo = QApplication.primaryScreen().availableGeometry()
            nx = self.x() + step
            if nx < geo.left() or nx > geo.right() - self.w:
                self.facing *= -1
                step = -step
            self.move(int(self.x() + step), self.y())
            self.state.window_x, self.state.window_y = self.x(), self.y()
        else:
            self.mode = "idle"
            self.leg = 0.0
            self.bob = math.sin(self.t * 2.8) * 1.8
            self.next_walk -= dt
            if self.next_walk <= 0:
                self.walk_left = self.rng.uniform(1.2, 2.8)
                self.facing = self.rng.choice((-1, 1))
                self.next_walk = self.rng.uniform(7.0, 16.0)

        self.tail = math.sin(self.t * 4.0) * 0.5
        self.arm = math.sin(self.t * 3.0) * 0.3
        self.squash = max(0.0, self.squash - dt * 2.5)
        self.recoil = max(0.0, self.recoil - dt * 3.0)
        self.gun = max(-0.4, min(0.4, self.gun))
        self.action_t = max(0.0, self.action_t - dt)

        # 粒子
        for p in self.particles:
            p["age"] += dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
        self.particles = [p for p in self.particles if p["age"] < p["life"]]

        # 拾取物靠近自动吸收
        center = self.geometry().center()
        for item in list(self.pickups):
            if (item.geometry().center() - center).manhattanLength() < 48:
                self._collect(item)

        # 每 30 秒自动存档
        if now - self._last_save > 30:
            self.state.window_x, self.state.window_y = self.x(), self.y()
            self.state.save()
            self._last_save = now

        self._render()

    def _render(self):
        pose = sprites.Pose(
            state=self.mode,
            t=self.t,
            facing=self.facing,
            bob=self.bob,
            squash=self.squash,
            blink=self.blink,
            leg=self.leg,
            tail=self.tail,
            arm=self.arm,
            gun=self.gun,
            recoil=self.recoil,
            action_t=self.action_t,
            particles=tuple(sprites.Particle(
                p["kind"], p["x"], p["y"],
                p["size"] * max(0.35, 1.0 - p["age"] / p["life"] * 0.55))
                for p in self.particles),
        )
        # macOS 用 Qt 原生 alpha 通道，直接取 RGBA（Win 版的 to_display 色键仅给 Win32 用）
        # v2.8.20：不再调用 setMask(QBitmap)——Qt 6.12/macOS 下会裁掉整个绘制内容；
        # 空白区域改由 NSWindow.setIgnoresMouseEvents 做逐帧像素命中穿透。
        rgba = sprites._draw_skin(pose, SCALE)
        self._rgba = rgba
        img = _rgba_to_qimage(rgba)
        self.pix = QPixmap.fromImage(img)
        self.update()

    def paintEvent(self, _ev):
        if not self.pix.isNull():
            QPainter(self).drawPixmap(0, 0, self.pix)

    def closeEvent(self, ev):
        if self._closing:
            return
        self._closing = True
        self.timer.stop()
        self._hit_timer.stop()
        self.state.window_x, self.state.window_y = self.x(), self.y()
        self.state.save()
        self._clear_pid()
        for item in list(self.pickups):
            item.close()
        self.bubble.close()
        super().closeEvent(ev)


def main(skin: str | None = None, keep_alive: bool = False) -> int:
    parser = argparse.ArgumentParser(description="原版伙伴 macOS 版")
    parser.add_argument("--skin", default=skin or os.environ.get("PARTNER_SKIN", "xiaolv"),
                        help="xiaolv / dahu / xiaomao / xiaoxue / xiaoju / xiaozi")
    args, _ = parser.parse_known_args()
    # 调色板已在 import 阶段按 PARTNER_SKIN 选定；这里只做校验
    assert config.SKIN == args.skin, "启动皮肤未正确绑定：%s != %s" % (config.SKIN, args.skin)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    win = OriginalPartnerWindow(config.SKIN, keep_alive=keep_alive)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
