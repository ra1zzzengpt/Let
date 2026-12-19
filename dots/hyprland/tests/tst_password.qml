import QtQuick
import QtQuick.Controls.Basic
import QtTest
import "../config/sddm/minimal-hyprland" as Theme

TestCase {
    name: "PasswordFeedback"
    when: windowShown
    width: 320; height: 60
    visible: true

    TextField {
        id: input
        anchors.fill: parent
        echoMode: TextInput.Password
        passwordMaskDelay: 0
        color: "transparent"
        Theme.PasswordFeedback {
            id: feedback
            anchors.fill: parent
            count: input.length
            ink: "white"
        }
    }

    function dot(position) {
        for (let item of feedback.children)
            if (item.position === position) return item
        return null
    }
    function cleanup() { input.clear() }

    function test_morph() {
        input.forceActiveFocus()
        keyClick(Qt.Key_X)
        compare(feedback.count, 1)
        const first = dot(0)
        compare(first.progress, 0)
        tryCompare(first, 'progress', 1, 1000)
        compare(first.width, 12)
        compare(first.x + first.width/2, 160)
        input.insert(1, 'xxx')
        compare(dot(0), first)
        compare(first.progress, 1)
        compare(dot(1).progress, 0)
        compare(dot(2).petals, 4)
        compare(dot(3).petals, 6)
        tryCompare(dot(3), 'progress', 1, 1000)
        keyClick(Qt.Key_Backspace)
        compare(feedback.count, 3)
        compare(dot(3), null)
        keyClick(Qt.Key_X)
        compare(dot(3).progress, 0)
    }

    function test_overflow_and_reset() {
        const n = feedback.capacity
        input.insert(0, 'x'.repeat(n + 4))
        compare(feedback.first, 4)
        compare(dot(3), null)
        verify(dot(4).x > 0)
        verify(dot(n+3).x < feedback.width)
        input.remove(n+3, n+4)
        compare(dot(3).progress, 1)
        input.clear()
        compare(feedback.count, 0)
        compare(dot(0), null)
        input.insert(0, 'x')
        compare(dot(0).progress, 0)
    }
}
