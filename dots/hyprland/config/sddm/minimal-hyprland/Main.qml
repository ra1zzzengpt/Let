pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: root
    width: 1920; height: 1080
    color: "#131313"
    property color foreground: "#e3e3e3"
    property color muted: "#c6c6c6"
    property color primary: "#c5c5c5"
    property string uiFont: "Google Sans"
    FontLoader { id: bubbleFont; source: "homelet_bubble.ttf" }
    property bool busy: false
    property bool entered: false
    property bool leaving: false
    Component.onCompleted: entered = true
    Timer {
        id: powerTimer; interval: 260
        onTriggered: { if (root.powerAction === "restart") sddm.reboot(); else sddm.powerOff() }
    }
    property string powerAction: ""
    property date now: new Date()
    property real uiScale: Math.max(0.65, Math.min(width / 1280, height / 900, 1.25))

    function signIn() {
        if (busy || user.currentIndex < 0 || session.currentIndex < 0) return
        busy = true
        message.text = "Signing in…"
        sddm.login(user.currentText, password.text, session.currentIndex)
    }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: root.now = new Date() }
    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            message.text = "Couldn't sign in. Check your password and try again."
            password.text = ""
            password.forceActiveFocus()
        }
        function onLoginSucceeded() { message.text = "Welcome back"; root.leaving = true }
    }
    Image { anchors.fill: parent; source: "wallpaper.png"; fillMode: Image.PreserveAspectCrop }

    component MaterialButton: Button {
        id: control
        property bool prominent: false
        font.family: root.uiFont
        font.pixelSize: 14
        implicitHeight: 48
        scale: down ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
        leftPadding: 20; rightPadding: 20
        contentItem: Text {
            text: control.text; font: control.font
            color: !control.enabled ? "#969696" : control.prominent ? "#2a2a2a" : root.foreground
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 24
            color: control.prominent ? (control.hovered ? "#dbdbdb" : root.primary) : (control.hovered ? "#3e3e3e" : "#2d2d2d")
            border.width: control.activeFocus ? 2 : 0
            border.color: root.primary
            Behavior on color { ColorAnimation { duration: 140 } }
        }
    }
    component MaterialCombo: ComboBox {
        id: control
        font.family: root.uiFont; font.pixelSize: 14
        implicitHeight: 48
        leftPadding: 16; rightPadding: 40
        textRole: "name"
        contentItem: Text {
            text: control.displayText; font: control.font; color: root.foreground
            verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
        }
        indicator: Text {
            text: "⌄"; color: root.primary; font.pixelSize: 24
            anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
        }
        background: Rectangle {
            radius: 16; color: "#2d2d2d"
            border.width: 1; border.color: control.activeFocus ? root.primary : "#454545"
        }
        delegate: ItemDelegate {
            id: choice
            required property int index
            required property var model
            width: control.width - 12; height: 44
            highlighted: control.highlightedIndex === choice.index
            contentItem: Text { text: choice.model.name; color: root.foreground; font: control.font; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
            background: Rectangle { radius: 12; color: choice.highlighted ? "#414141" : "transparent" }
        }
        popup: Popup {
            enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160 } }
            exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 120 } }
            y: control.height + 6; width: control.width
            padding: 6
            implicitHeight: Math.min(contentItem.implicitHeight + 12, 250)
            contentItem: ListView {
                clip: true; implicitHeight: contentHeight
                model: control.popup.visible ? control.delegateModel : null
                currentIndex: control.highlightedIndex
                ScrollIndicator.vertical: ScrollIndicator {}
            }
            background: Rectangle { color: "#2d2d2d"; radius: 20; border.color: "#5c5c5c" }
        }
    }
    Item {
        anchors.centerIn: parent
        width: root.width / root.uiScale; height: root.height / root.uiScale
        opacity: root.entered && !root.leaving ? 1 : 0
        scale: root.uiScale * (root.entered && !root.leaving ? 1 : 0.96)
        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Behavior on scale { NumberAnimation { duration: 360; easing.type: Easing.OutCubic } }
        ColumnLayout {
            anchors.centerIn: parent
            width: Math.min(420, parent.width - 48)
            spacing: 18
            Item {
                Layout.fillWidth: true; Layout.preferredHeight: 218

                Text {
                    anchors.centerIn: parent
                    text: Qt.formatDateTime(root.now, "HH\nmm")
                    color: "#dbdbdb"; font.family: bubbleFont.name; font.pixelSize: 88
                }
            }
            Text {
                text: Qt.formatDateTime(root.now, "dddd, d MMMM")
                color: root.muted; font.family: root.uiFont; font.pixelSize: 16
                Layout.alignment: Qt.AlignHCenter
            }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: form.implicitHeight + 48
                color: "#1f1f1f"; radius: 32; border.color: "#454545"
                ColumnLayout {
                    id: form
                    anchors.fill: parent; anchors.margins: 24
                    spacing: 12
                    Text { text: "Welcome back"; color: root.foreground; font.family: root.uiFont; font.pixelSize: 26; font.weight: Font.DemiBold }
                    Text { text: "Your space, ready when you are."; color: root.muted; font.family: root.uiFont; font.pixelSize: 13; Layout.bottomMargin: 8 }
                    MaterialCombo {
                        id: user; Layout.fillWidth: true; model: userModel
                        currentIndex: Math.max(0, userModel.lastIndex); enabled: !root.busy
                        Accessible.name: "User"
                    }
                    TextField {
                        id: password; Layout.fillWidth: true; Layout.preferredHeight: 60
                        placeholderText: "Password"; echoMode: TextInput.Password; focus: true
                        passwordMaskDelay: 0
                        enabled: !root.busy; selectByMouse: true
                        horizontalAlignment: TextInput.AlignHCenter
                        verticalAlignment: TextInput.AlignVCenter
                        onAccepted: root.signIn()
                        color: "transparent"; cursorDelegate: Item {}
                        placeholderTextColor: root.muted
                        selectionColor: "transparent"; selectedTextColor: "transparent"
                        font.family: root.uiFont; font.pixelSize: 16
                        Accessible.name: "Password"
                        PasswordFeedback {
                            anchors.fill: parent
                            anchors.leftMargin: 18; anchors.rightMargin: 18
                            count: password.length
                            ink: root.foreground
                        }
                        background: Rectangle {
                            radius: height / 2; color: "#2d2d2d"
                            border.color: password.activeFocus ? root.primary : "#5c5c5c"
                            border.width: password.activeFocus ? 2 : 1
                            Behavior on border.color { ColorAnimation { duration: 180 } }
                        }
                    }
                    MaterialCombo {
                        id: session; Layout.fillWidth: true; model: sessionModel
                        currentIndex: Math.max(0, sessionModel.lastIndex); enabled: !root.busy
                        Accessible.name: "Desktop session"
                    }
                    MaterialButton {
                        Layout.fillWidth: true; text: root.busy ? "Signing in…" : "Sign in"
                        prominent: true; enabled: !root.busy
                        onClicked: root.signIn()
                    }
                    Text {
                        id: message; Layout.fillWidth: true; visible: text.length > 0
                        color: "#c3c3c3"; font.family: root.uiFont; font.pixelSize: 12
                        wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
                        Accessible.role: Accessible.AlertMessage
                    }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter; spacing: 12
                MaterialButton { text: "Restart"; visible: sddm.canReboot; enabled: !root.busy; onClicked: root.powerAction = "restart" }
                MaterialButton { text: "Power off"; visible: sddm.canPowerOff; enabled: !root.busy; onClicked: root.powerAction = "power off" }
            }
            RowLayout {
                visible: root.powerAction !== ""; Layout.alignment: Qt.AlignHCenter
                MaterialButton {
                    text: "Confirm " + root.powerAction; prominent: true
                    enabled: !root.leaving
                    onClicked: { root.leaving = true; root.busy = true; powerTimer.start() }
                }
                MaterialButton { text: "Cancel"; onClicked: root.powerAction = "" }
            }
        }
        Row {
            anchors.bottom: parent.bottom; anchors.bottomMargin: 20; anchors.horizontalCenter: parent.horizontalCenter
            spacing: 8
            Image { source: "settings-logo.svg"; sourceSize.width: 24; sourceSize.height: 24 }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "LET  /  MATERIAL"; color: "#969696"; font.family: root.uiFont; font.pixelSize: 11; font.letterSpacing: 2
            }
        }
    }
}
