// Tuanzi Guide. Window-scoped capture, on-device OCR and identity-checked presses.
// Executed inside the host process so macOS attributes permissions to this app.
import Foundation
import AppKit
import Vision
import ScreenCaptureKit
import ApplicationServices

typealias Object = [String:Any]
struct Failure: Error { let text:String; init(_ text:String) {self.text=text} }
func numbers(_ r:CGRect) -> [Double] { [r.minX, r.minY, r.width, r.height] }
func matches(_ a:[Double],_ b:[Double]) -> Bool {
    a.count == 4 && b.count == 4 && zip(a,b).allSatisfy { abs($0-$1) < 1.5 }
}
func entries() -> [Object] {
    (CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID) as? [Object]) ?? []
}
func rect(_ d:Object)->CGRect? {
    guard let info = d["kCGWindowBounds"] as? NSDictionary else {return nil}
    return CGRect(dictionaryRepresentation:info)
}
func permitted(_ bundle:String)->Bool {
    let s = bundle.lowercased()
    return !s.isEmpty && !["loginwindow","securityagent","keychain","password","1password","bitwarden","systempreferences","settings","authenticator","wallet","terminal","iterm","keepass","securityui","pinentry","protonpass"].contains(where:s.contains)
}
func windows()->[Object] {
    return entries().compactMap { d -> Object? in
        guard let pid = d["kCGWindowOwnerPID"] as? Int32, pid != getpid(),
              d["kCGWindowLayer"] as? Int == 0, let r=rect(d), r.width>120,r.height>80,
              let wid = d["kCGWindowNumber"] as? Int, let owner=d["kCGWindowOwnerName"] as? String,
              let app=NSRunningApplication(processIdentifier:pid), app.activationPolicy == .regular,
              let bundle=app.bundleIdentifier, permitted(bundle) else { return nil }
        let title=d["kCGWindowName"] as? String ?? ""
        return ["id":wid,"pid":Int(pid),"owner":owner,"title":String(title.prefix(84)), "bounds":numbers(r), "bundle":bundle]
    }
}
func current(_ req:Object, strict:Bool = false)throws->Object {
    guard let id=req["id"] as? Int, let pid=req["pid"] as? Int,
          let w=windows().first(where:{$0["id"] as? Int == id && $0["pid"] as? Int == pid && $0["bundle"] as? String == req["bundle"] as? String})
    else {throw Failure("Window closed or hidden. Choose it again.")}
    if strict && (!matches(req["bounds"] as? [Double] ?? [], w["bounds"] as? [Double] ?? []) || w["title"] as? String != req["title"] as? String) {
        throw Failure("Window changed. Scan again.")
    }
    return w
}
func recognize(_ image:CGImage) throws -> [Object] {
    let request=VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    let supported=try request.supportedRecognitionLanguages()
    let preferred=["zh-Hans","en-US","zh-Hant"].filter(supported.contains)
    if !preferred.isEmpty {request.recognitionLanguages=preferred}
    request.usesLanguageCorrection = true
    request.minimumTextHeight=0.004
    try VNImageRequestHandler(cgImage:image, orientation:.up).perform([request])
    return (request.results ?? []).compactMap { observation -> Object? in
        guard let match=observation.topCandidates(1).first else {return nil}
        let text=match.string.trimmingCharacters(in:.whitespacesAndNewlines)
        guard !text.isEmpty else {return nil}
        let b=observation.boundingBox
        return ["text":String(text.prefix(180)), "confidence":match.confidence,
                "box":[b.minX,1-b.maxY,b.width,b.height]]
    }
}
final class Capture {
    let done=DispatchSemaphore(value:0)
    var image:CGImage?
    func take(_ id:Int,_ pid:Int,_ bounds:[Double]) throws -> CGImage {
        guard CGPreflightScreenCaptureAccess() else {throw Failure("Allow Screen Recording in macOS, then restart Tuanzi Guide.")}
        Task.detached { [self] in
            defer { done.signal() }
            do {
                let content=try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly:true)
                guard let win=content.windows.first(where:{Int($0.windowID)==id && $0.owningApplication?.processID==pid_t(pid)}), matches(numbers(win.frame),bounds) else {return}
                let filter=SCContentFilter(desktopIndependentWindow: win)
                let cfg=SCStreamConfiguration()
                let scale=min(2.0, 3200/max(win.frame.width,win.frame.height))
                cfg.width=Int(win.frame.width*scale)
                cfg.height=Int(win.frame.height*scale)
                cfg.showsCursor=false
                cfg.ignoreShadowsSingleWindow=true
                image=try await SCScreenshotManager.captureImage(contentFilter:filter,configuration:cfg)
            } catch {return}
        }
        guard done.wait(timeout:.now()+8) == .success, let image else {throw Failure("Couldn’t read that window. Bring it forward, check Screen Recording and try again.")}
        return image
    }
}
func value(_ e:AXUIElement,_ attr:String)->CFTypeRef? {
    var result:CFTypeRef?
    guard AXUIElementCopyAttributeValue(e,attr as CFString,&result) == .success else {return nil}
    return result
}
func node(_ e:AXUIElement,_ attr:String)->AXUIElement? {
    guard let result=value(e,attr),CFGetTypeID(result)==AXUIElementGetTypeID() else {return nil}
    return (result as! AXUIElement)
}
func normalized(_ text:String)->String {
    text.folding(options:[.caseInsensitive,.widthInsensitive],locale:nil).filter { !$0.isWhitespace }
}
let pressRoles:Set<String> = ["AXButton","AXRadioButton","AXCheckBox","AXTab","AXPopUpButton","AXLink","AXMenuButton","AXDisclosureTriangle"]
func controlName(_ element:AXUIElement) -> String {
    (value(element,kAXTitleAttribute) as? String).flatMap{$0.isEmpty ? nil:$0}
        ?? (value(element,kAXDescriptionAttribute) as? String ?? "")
}
func frame(_ e:AXUIElement) -> CGRect? {
    guard let p=value(e,kAXPositionAttribute), let s=value(e,kAXSizeAttribute),
          CFGetTypeID(p)==AXValueGetTypeID(), CFGetTypeID(s)==AXValueGetTypeID() else {return nil}
    var origin=CGPoint.zero, size=CGSize.zero
    guard AXValueGetValue(p as! AXValue,.cgPoint,&origin),
          AXValueGetValue(s as! AXValue,.cgSize,&size) else {return nil}
    return CGRect(origin:origin,size:size)
}
// Access only controls in one uniquely matched window. Never read text field values.
func controls(_ w:Object) -> [Object] {
    guard AXIsProcessTrusted(), let pid=w["pid"] as? Int, let bounds=w["bounds"] as? [Double] else {return []}
    let app=AXUIElementCreateApplication(pid_t(pid))
    AXUIElementSetMessagingTimeout(app,0.25)
    guard let windows=value(app,kAXWindowsAttribute) as? [AXUIElement] else {return []}
    let candidates=windows.filter { item in
        guard let r=frame(item) else {return false}
        return matches(numbers(r),bounds)
    }
    guard candidates.count==1, let root=candidates.first, let win=frame(root) else {return []}
    let deadline=ProcessInfo.processInfo.systemUptime+1.6
    var todo=[root], result=[Object]()
    for _ in 0..<450 {
        guard let e=todo.popLast(),ProcessInfo.processInfo.systemUptime<deadline else {break}
        guard let role=value(e,kAXRoleAttribute) as? String else {continue}
        if pressRoles.contains(role) {
            guard let r=frame(e), !r.isEmpty, win.contains(r),
                  value(e,kAXEnabledAttribute) as? Bool==true else {continue}
            let name=controlName(e).trimmingCharacters(in:.whitespacesAndNewlines)
            guard !name.isEmpty,name.count<=120 else {continue}
            var hit:AXUIElement?
            guard AXUIElementCopyElementAtPosition(app,Float(r.midX),Float(r.midY),&hit) == .success else {continue}
            for _ in 0..<5 {
                guard let item=hit else {break}
                if CFEqual(e,item) {
                    let box=[(r.minX-win.minX)/win.width,(r.minY-win.minY)/win.height,r.width/win.width,r.height/win.height]
                    var item:Object=["text":name,"box":box,"confidence":1.0]
                    if ["AXRadioButton","AXCheckBox","AXTab"].contains(role),let state=value(e,kAXValueAttribute) as? NSNumber {
                        item["selected"]=state.boolValue
                    }
                    result.append(item)
                    break
                }
                hit=node(item,kAXParentAttribute)
            }
        } else if !["AXTextField","AXTextArea","AXStaticText","AXImage","AXSecureTextField"].contains(role) {
            let children=(value(e,kAXVisibleChildrenAttribute) as? [AXUIElement])
                ?? (value(e,kAXChildrenAttribute) as? [AXUIElement]) ?? []
            todo.append(contentsOf:children.prefix(450-todo.count).reversed())
        }
    }
    return result
}
func validatePress(_ w:Object, _ req:Object, _ perform:Bool) throws -> Object {
    guard AXIsProcessTrusted() else {throw Failure("For assisted clicks, allow Accessibility in System Settings. Or click the highlighted control yourself.")}
    guard let pos=req["point"] as? [Double], pos.count==2, let expected=req["text"] as? String,
          let id=w["id"] as? Int,let pid=w["pid"] as? Int else {throw Failure("Select a control first.")}
    let pt=CGPoint(x:pos[0],y:pos[1])
    func exposed()->Bool {
        let top=entries().first { d in
            guard let r=rect(d),r.contains(pt), (d["kCGWindowLayer"] as? Int ?? -1)>=0,
                  d["kCGWindowOwnerPID"] as? Int32 != getpid(),(d["kCGWindowAlpha"] as? Double ?? 1)>0.01 else {return false}
            return true
        }
        return top?["kCGWindowNumber"] as? Int == id
    }
    guard exposed() else {throw Failure("The target is covered. Bring the window forward and scan again.")}
    let app=AXUIElementCreateApplication(pid_t(pid))
    AXUIElementSetMessagingTimeout(app,0.45)
    var target:AXUIElement?
    guard AXUIElementCopyElementAtPosition(app,Float(pt.x),Float(pt.y),&target) == .success else {throw Failure("Click this one yourself. No matching accessible control.")}
    for _ in 0..<5 {
        guard let element=target else {break}
        let role=value(element,kAXRoleAttribute) as? String ?? ""
        if pressRoles.contains(role) {
            let title=controlName(element)
            guard normalized(title)==normalized(expected),!title.isEmpty,value(element,kAXEnabledAttribute) as? Bool==true,
                  let axWin=node(element,kAXWindowAttribute),let bounds=frame(axWin),
                  matches(numbers(bounds),w["bounds"] as? [Double] ?? []) else {break}
            if perform {
                _ = try current(w,strict:true)
                guard exposed(), AXUIElementPerformAction(element,kAXPressAction as CFString) == .success else {throw Failure("Couldn’t confirm the press. Check the window before trying again.")}
            }
            return ["role":role,"pressed":perform]
        }
        target=node(element,kAXParentAttribute)
    }
    throw Failure("Pointing only. The control’s name or role couldn’t be verified.")
}
func perform(_ req:Object)throws->Object {
    switch req["op"] as? String {
    case "permissions": return ["screen":CGPreflightScreenCaptureAccess(),"control":AXIsProcessTrusted()]
    case "requestScreen": return ["granted":CGRequestScreenCaptureAccess()]
    case "requestControl":
        return ["granted":AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String:true] as CFDictionary)]
    case "type","scroll":
        let w=try current(req,strict:true)
        guard let pid=w["pid"] as? Int,NSWorkspace.shared.frontmostApplication?.processIdentifier==pid_t(pid),
              AXIsProcessTrusted(),let arg=req["argument"] as? String else {throw Failure("Keep the destination app in front.")}
        let app=AXUIElementCreateApplication(pid_t(pid))
        guard let win=node(app,kAXFocusedWindowAttribute),let r=frame(win),
              matches(numbers(r),w["bounds"] as? [Double] ?? []) else {throw Failure("The focused window changed.")}
        if req["op"] as? String=="scroll" {
            guard ["up","down"].contains(arg),
                  let ev=CGEvent(scrollWheelEvent2Source:nil,units:.pixel,wheelCount:1,wheel1:arg=="up" ? 480 : -480,wheel2:0,wheel3:0) else {throw Failure("Cannot scroll this window.")}
            ev.location=CGPoint(x:r.midX,y:r.midY)
            ev.postToPid(pid_t(pid))
            return ["sent":true]
        }
        guard let field=node(app,kAXFocusedUIElementAttribute),
              let role=value(field,kAXRoleAttribute) as? String, ["AXTextArea","AXTextField","AXComboBox"].contains(role),
              let host=node(field,kAXWindowAttribute),CFEqual(host,win),
              (value(field,kAXSubroleAttribute) as? String) != "AXSecureTextField",
              (value(field,"AXProtectedContent") as? Bool) != true,
              value(field,kAXValueAttribute) as? String == "",
              !arg.isEmpty,arg.count<=240,arg.rangeOfCharacter(from:.controlCharacters)==nil else {
            throw Failure("Focus an empty, editable non-password field first. Nothing was replaced.")
        }
        guard AXUIElementSetAttributeValue(field,kAXValueAttribute as CFString,arg as CFString) == .success,
              value(field,kAXValueAttribute) as? String == arg else {throw Failure("Couldn’t verify the text. Check the field.")}
        return ["typed":true]
    case "front":
        let w=try current(req)
        guard let pid=w["pid"] as? Int, let app=NSRunningApplication(processIdentifier:pid_t(pid)) else {throw Failure("Open the app first.")}
        if !app.isActive {app.activate(options:[])}
        return w
    case "windows": return ["windows":windows()]
    case "check": return try current(req,strict:true)
    case "ocr":
        guard let str=req["png"] as? String, let data=Data(base64Encoded:str),
              let image=NSBitmapImageRep(data:data)?.cgImage else {throw Failure("Couldn’t read preview.")}
        return ["labels":try recognize(image)]
    case "scan":
        let w=try current(req)
        let buttons=controls(w)
        var labels=[Object]()
        if CGPreflightScreenCaptureAccess() && req["controlsOnly"] as? Bool != true {
            do {
                let image=try Capture().take(w["id"] as! Int,w["pid"] as! Int,w["bounds"] as! [Double])
                labels=try recognize(image)
            } catch {
                if buttons.isEmpty {throw error}
            }
        } else if buttons.isEmpty {
            throw Failure("No accessible buttons here. Use Switch window to enable Screen Recording for text or Accessibility for clicks.")
        }
        // Keep the button geometry when Vision also saw its title.
        labels.removeAll { label in
            guard let box=label["box"] as? [CGFloat],let name=label["text"] as? String else {return false}
            return buttons.contains { button in
                guard let b=button["box"] as? [CGFloat],let t=button["text"] as? String else {return false}
                return normalized(t)==normalized(name) && CGRect(x:b[0],y:b[1],width:b[2],height:b[3])
                    .contains(CGPoint(x:box[0]+box[2]/2,y:box[1]+box[3]/2))
            }
        }
        return ["window":try current(w,strict:true),"labels":buttons+labels]
    case "probe","press":
        return try validatePress(current(req,strict:true),req,req["op"] as? String == "press")
    default:throw Failure("Unknown action.")
    }
}
@_cdecl("tuanzi_call") public func invoke(_ raw:UnsafePointer<CChar>)->UnsafeMutablePointer<CChar>? {
    return autoreleasepool {
        let answer:Object
        do {
            let req=try JSONSerialization.jsonObject(with:Data(String(cString:raw).utf8)) as? Object ?? [:]
            answer=try perform(req)
        } catch let err as Failure {answer=["error":err.text]}
          catch {answer=["error":"Couldn’t read the text. Try a larger window."]}
        guard let data=try? JSONSerialization.data(withJSONObject:answer),let text=String(data:data,encoding:.utf8) else {return nil}
        return strdup(text)
    }
}
@_cdecl("tuanzi_free") public func releaseResponse(_ p:UnsafeMutableRawPointer) { free(p) }
