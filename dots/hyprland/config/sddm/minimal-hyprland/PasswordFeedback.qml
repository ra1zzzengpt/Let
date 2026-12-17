pragma ComponentBehavior: Bound
import QtQuick

// Mirrors material-lock.patch. Only the length reaches this visual layer.
Item {
    id: feedback
    required property int count
    required property color ink
    readonly property real dotSize: height * 0.30
    readonly property real pitch: dotSize * 1.35
    readonly property int capacity: Math.max(1, Math.floor(width / Math.max(1, pitch)))
    readonly property int first: Math.max(0, count - capacity)
    clip: true

    // Reuse a bounded set of delegates: typing must not restart older animations.
    Repeater {
        id: marks
        model: feedback.capacity
        delegate: Item {
            id: mark
            required property int index
            // The newest position congruent to index, or a negative unused slot.
            readonly property int position: index + feedback.capacity *
                Math.floor((feedback.count - 1 - index) / feedback.capacity)
            readonly property int motif: position % 4
            readonly property int petals: motif === 2 ? 4 : motif === 3 ? 6 : 0
            property int previous: -1
            property real appear: 1
            property real progress: 1
            readonly property real settle: progress * progress * (3 - 2 * progress)
            readonly property real settledSize: Math.round(feedback.dotSize * 0.63 / 2) * 2
            readonly property real orbit: petals ? width * 0.24 * (1 - settle) : 0
            readonly property real diameter: width - 2 * orbit
            width: appear * (feedback.dotSize * 0.95 * (1 - settle) + settledSize * settle)
            height: width
            visible: position >= 0
            x: (feedback.width - width) / 2 + feedback.pitch *
               (position - (feedback.first + feedback.count - 1) / 2)
            anchors.verticalCenter: parent.verticalCenter
            onPositionChanged: {
                if (position >= 0 && position > previous) {
                    birth.restart()
                } else {
                    // Backspace may reveal an old dot at the left edge.
                    birth.stop()
                    appear = 1
                    progress = 1
                }
                previous = position
            }
            SequentialAnimation {
                id: birth
                PropertyAction { target: mark; property: "progress"; value: 0 }
                NumberAnimation { target: mark; property: "appear"; from: 0; to: 1; duration: 120; easing.type: Easing.OutCubic }
                PauseAnimation { duration: 60 }
                NumberAnimation { target: mark; property: "progress"; from: 0; to: 1; duration: 240 }
            }
            Rectangle {
                anchors.centerIn: parent
                color: feedback.ink
                width: mark.diameter; height: width
                radius: width * (mark.petals ? 0.5 : 0.18 + 0.32 * mark.settle)
                rotation: (mark.motif === 0 ? 45 : -15) * (1 - mark.settle)
            }
            Repeater {
                model: mark.petals
                delegate: Rectangle {
                    required property int index
                    readonly property real angle: 2 * Math.PI * index / Math.max(1, mark.petals)
                                                 + (1 - mark.settle) * Math.PI / 4
                    visible: mark.progress < 1
                    color: feedback.ink
                    width: mark.diameter; height: width; radius: width / 2
                    x: mark.orbit * (1 + Math.cos(angle))
                    y: mark.orbit * (1 + Math.sin(angle))
                }
            }
        }
    }
}
