// Isolated, local test surface for ScreenCaptureKit and AXPress. No networking.
import AppKit
class Fixture: NSObject, NSApplicationDelegate {
    var window:NSWindow!
    let status=NSTextField(labelWithString:"Choose a flavor")
    func applicationDidFinishLaunching(_ event:Notification) {
        window=NSWindow(contentRect:NSRect(x:120,y:300,width:465,height:244),styleMask:[.titled,.closable],backing:.buffered,defer:false)
        window.title="Tuanzi Guide • Control test"
        if let r=NSScreen.main?.visibleFrame {
            window.setFrameOrigin(NSPoint(x:r.minX+60,y:r.maxY-300))
        }
        status.frame=NSRect(x:30,y:158,width:400,height:44)
        status.font=NSFont.systemFont(ofSize:24,weight:.medium)
        window.contentView!.addSubview(status)
        for (i,name) in ["Matcha","Lemon","Peach"].enumerated(){
            let b=NSButton(title:name,target:self,action:#selector(pick))
            b.bezelStyle = .rounded
            b.controlSize = .large
            b.frame=NSRect(x:25+138*i,y:78,width:130,height:45)
            window.contentView!.addSubview(b)
        }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        DispatchQueue.main.asyncAfter(deadline:.now()+45){ NSApp.terminate(nil) }
    }
    @objc func pick(_ button:NSButton){ status.stringValue=button.title+" selected" }
}
let app=NSApplication.shared
let fixture=Fixture()
app.setActivationPolicy(.regular)
app.delegate=fixture
app.run()
