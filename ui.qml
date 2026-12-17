import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 1360
    height: 800
    visible: true
    title: "Media Hub"
    color: "#111111"

    property var navItems: [
        { id: "search", icon: "🔍", label: "Search (/)" },
        { id: "home", icon: "🏠", label: "Home (1)" },
        { id: "movies", icon: "🎬", label: "Movies (2)" },
        { id: "tv", icon: "📺", label: "TV Shows (3)" },
        { id: "home_videos", icon: "📹", label: "Home Videos (4)" },
        { id: "home_photos", icon: "🖼️", label: "Home Photos (5)" },
        { id: "music", icon: "🎵", label: "Music (6)" }
    ]

    property var spotlightData: []
    property var allRowsData: []
    property var homePhotosData: []

    property int activeNavIndex: 1
    property string focusZone: "CONTENT"
    property int railIndex: 1
    property int currentRow: 0
    property int currentCol: 0
    property string searchQuery: ""
    property bool searchOpen: false
    property bool modalOpen: false
    property bool photoViewerOpen: false
    property int photoIndex: 0
    property bool musicPlaying: false
    property string statusText: "Keyboard + Gamepad Ready"

    function filteredRows() {
        var q = searchQuery.trim().toLowerCase();
        var navId = navItems[activeNavIndex].id;
        var rows = allRowsData || [];

        if (navId === "movies") rows = rows.filter(function(r) { return r.category === "movies"; });
        else if (navId === "tv") rows = rows.filter(function(r) { return r.category === "tv"; });
        else if (navId === "home_videos") rows = rows.filter(function(r) { return r.category === "home_videos"; });
        else if (navId === "home_photos") rows = rows.filter(function(r) { return r.category === "home_photos"; });
        else if (navId === "music") rows = rows.filter(function(r) { return r.category === "music"; });

        if (!q) return rows;

        var out = [];
        for (var i = 0; i < rows.length; i++) {
            var r = rows[i];
            var matched = (r.items || []).filter(function(it) {
                return (it.name || "").toLowerCase().indexOf(q) !== -1 ||
                       (it.meta || "").toLowerCase().indexOf(q) !== -1 ||
                       (it.desc || "").toLowerCase().indexOf(q) !== -1;
            });
            if (matched.length > 0) {
                out.push({ title: r.title, category: r.category, items: matched });
            }
        }
        return out;
    }

    function focusedItem() {
        if (currentRow === 0 && spotlightData.length > 0) {
            return spotlightData[Math.min(currentCol, spotlightData.length - 1)];
        }
        var rows = filteredRows();
        var r = rows[currentRow - 1];
        if (!r || !r.items || r.items.length === 0) {
            return spotlightData[0] || { name: "Media Hub", kicker: "", meta: "", tags: "", desc: "", color: "#294c60", trailerYtId: "", rawPath: "", filePath: "" };
        }
        return r.items[Math.min(currentCol, r.items.length - 1)];
    }

    function selectNav(idx) {
        activeNavIndex = idx;
        railIndex = idx;
        currentRow = 0;
        currentCol = 0;
        if (navItems[idx].id === "search") {
            searchOpen = true;
            searchField.forceActiveFocus();
        } else {
            searchOpen = false;
            searchQuery = "";
            searchField.text = "";
            navFocusScope.forceActiveFocus();
        }
    }

    function openPhotoAt(idx) {
        if (!homePhotosData || homePhotosData.length === 0) return;
        photoIndex = Math.max(0, Math.min(idx, homePhotosData.length - 1));
        photoViewerOpen = true;
    }

    function stepPhoto(delta) {
        if (!homePhotosData || homePhotosData.length === 0) return;
        photoIndex = (photoIndex + delta + homePhotosData.length) % homePhotosData.length;
    }

    function closePhotoViewer() {
        photoViewerOpen = false;
        navFocusScope.forceActiveFocus();
    }

    function openSelected() {
        var item = focusedItem();
        var rows = filteredRows();
        var cat = (currentRow > 0 && rows[currentRow - 1]) ? rows[currentRow - 1].category : "";

        if (cat === "home_photos" || navItems[activeNavIndex].id === "home_photos") {
            if (homePhotosData.length > 0) {
                var idx = 0;
                for (var i = 0; i < homePhotosData.length; i++) {
                    if (homePhotosData[i].rawPath === item.rawPath || homePhotosData[i].name === item.name) {
                        idx = i;
                        break;
                    }
                }
                openPhotoAt(idx);
                return;
            }
        }

        if (item.rawPath && item.rawPath.length > 0) {
            appBridge.playLocalMedia(item.rawPath, cat || "home_videos");
            return;
        }

        modalOpen = true;
        if (item.trailerYtId) {
            appBridge.playTrailer(item.trailerYtId, item.name);
        }
    }

    function closeModal() {
        appBridge.stopAllMedia();
        modalOpen = false;
        navFocusScope.forceActiveFocus();
    }

    function handleAction(act) {
        if (act === "TOGGLE_MUSIC") {
            appBridge.togglePlayback();
            return;
        }
        if (photoViewerOpen) {
            if (act === "LEFT") stepPhoto(-1);
            else if (act === "RIGHT") stepPhoto(1);
            else if (act === "BACK" || act === "SELECT") closePhotoViewer();
            return;
        }
        if (modalOpen) {
            if (act === "BACK") closeModal();
            return;
        }
        if (act === "OPEN_SEARCH") {
            focusZone = "CONTENT";
            selectNav(0);
            return;
        }
        if (act.indexOf("JUMP_NAV_") === 0) {
            var j = parseInt(act.replace("JUMP_NAV_", ""), 10);
            if (j >= 0 && j < navItems.length) {
                focusZone = "CONTENT";
                selectNav(j);
            }
            return;
        }
        if (act === "NEXT_NAV") {
            focusZone = "CONTENT";
            selectNav((activeNavIndex + 1) % navItems.length);
            return;
        }
        if (act === "PREV_NAV") {
            focusZone = "CONTENT";
            selectNav((activeNavIndex - 1 + navItems.length) % navItems.length);
            return;
        }
        if (act === "BACK") {
            if (searchField.activeFocus) {
                navFocusScope.forceActiveFocus();
                return;
            }
            if (searchOpen) {
                searchOpen = false;
                searchQuery = "";
                searchField.text = "";
                selectNav(1);
            }
            return;
        }

        if (focusZone === "RAIL") {
            if (act === "UP") railIndex = (railIndex - 1 + navItems.length) % navItems.length;
            else if (act === "DOWN") railIndex = (railIndex + 1) % navItems.length;
            else if (act === "RIGHT" || act === "SELECT") {
                focusZone = "CONTENT";
                selectNav(railIndex);
            }
            return;
        }

        var rows = filteredRows();
        var maxRow = rows.length;
        var rowLen = currentRow === 0 ? spotlightData.length : ((rows[currentRow - 1] && rows[currentRow - 1].items.length) || 1);

        if (act === "LEFT") {
            if (currentCol > 0) currentCol--;
            else {
                focusZone = "RAIL";
                railIndex = activeNavIndex;
            }
        } else if (act === "RIGHT") {
            if (currentCol < rowLen - 1) currentCol++;
        } else if (act === "UP") {
            if (currentRow > 0) {
                currentRow--;
                var prevLen = currentRow === 0 ? spotlightData.length : ((rows[currentRow - 1] && rows[currentRow - 1].items.length) || 1);
                currentCol = Math.min(currentCol, Math.max(0, prevLen - 1));
            } else if (searchOpen) {
                searchField.forceActiveFocus();
            }
        } else if (act === "DOWN") {
            if (currentRow < maxRow) {
                currentRow++;
                var nextLen = (rows[currentRow - 1] && rows[currentRow - 1].items.length) || 1;
                currentCol = Math.min(currentCol, Math.max(0, nextLen - 1));
            }
        } else if (act === "SELECT") {
            openSelected();
        }
    }

    Connections {
        target: appBridge
        function onAction(act) { root.handleAction(act) }
        function onControllerStatus(st) { root.statusText = st }
        function onMusicStateChanged(playing) { root.musicPlaying = playing }
    }

    FocusScope {
        id: navFocusScope
        anchors.fill: parent
        focus: true

        Keys.onPressed: function(event) {
            if (searchField.activeFocus && event.key !== Qt.Key_Escape) return;

            if (event.key === Qt.Key_Left || event.key === Qt.Key_A) { root.handleAction("LEFT"); event.accepted = true; }
            else if (event.key === Qt.Key_Right || event.key === Qt.Key_D) { root.handleAction("RIGHT"); event.accepted = true; }
            else if (event.key === Qt.Key_Up || event.key === Qt.Key_W) { root.handleAction("UP"); event.accepted = true; }
            else if (event.key === Qt.Key_Down || event.key === Qt.Key_S) { root.handleAction("DOWN"); event.accepted = true; }
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) { root.handleAction("SELECT"); event.accepted = true; }
            else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace) { root.handleAction("BACK"); event.accepted = true; }
            else if (event.key === Qt.Key_Slash || event.key === Qt.Key_F) { root.handleAction("OPEN_SEARCH"); event.accepted = true; }
            else if (event.key === Qt.Key_X || event.key === Qt.Key_M) { root.handleAction("TOGGLE_MUSIC"); event.accepted = true; }
            else if (event.key === Qt.Key_BracketRight || event.key === Qt.Key_E) { root.handleAction("NEXT_NAV"); event.accepted = true; }
            else if (event.key === Qt.Key_BracketLeft || event.key === Qt.Key_Q) { root.handleAction("PREV_NAV"); event.accepted = true; }
            else if (event.key === Qt.Key_1) { root.handleAction("JUMP_NAV_1"); event.accepted = true; }
            else if (event.key === Qt.Key_2) { root.handleAction("JUMP_NAV_2"); event.accepted = true; }
            else if (event.key === Qt.Key_3) { root.handleAction("JUMP_NAV_3"); event.accepted = true; }
            else if (event.key === Qt.Key_4) { root.handleAction("JUMP_NAV_4"); event.accepted = true; }
            else if (event.key === Qt.Key_5) { root.handleAction("JUMP_NAV_5"); event.accepted = true; }
            else if (event.key === Qt.Key_6) { root.handleAction("JUMP_NAV_6"); event.accepted = true; }
        }

        // Left Icon Rail (No Shutdown Menu)
        Rectangle {
            id: sideRail
            width: 72
            height: parent.height - musicBar.height
            color: "#0a0a0a"
            z: 20

            Column {
                anchors.top: parent.top
                anchors.topMargin: 24
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 14

                Repeater {
                    model: root.navItems
                    delegate: Rectangle {
                        property bool isFocused: root.focusZone === "RAIL" && root.railIndex === index
                        property bool isActive: root.activeNavIndex === index
                        width: 44
                        height: 44
                        radius: 10
                        color: isFocused ? "#222222" : "transparent"
                        border.color: isFocused ? "#ffffff" : (isActive ? "#E50914" : "transparent")
                        border.width: isFocused ? 2 : (isActive ? 2 : 0)

                        Text {
                            anchors.centerIn: parent
                            text: modelData.icon
                            font.pixelSize: 18
                        }
                    }
                }
            }
        }

        // Main Content Area
        Flickable {
            anchors.top: parent.top
            anchors.left: sideRail.right
            anchors.right: parent.right
            anchors.bottom: musicBar.top
            contentHeight: contentCol.height + 40
            clip: true
            contentY: Math.max(0, root.currentRow * 240 - 60)
            Behavior on contentY { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

            Column {
                id: contentCol
                width: parent.width

                RowLayout {
                    width: parent.width - 80
                    x: 40
                    topPadding: 20
                    bottomPadding: 10

                    Text {
                        text: root.navItems[root.activeNavIndex].label
                        color: "#ffffff"
                        font.pixelSize: 28
                        font.bold: true
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: root.statusText
                        color: "#cccccc"
                        font.pixelSize: 12
                    }
                    Text {
                        text: "MEDIAHUB"
                        color: "#E50914"
                        font.pixelSize: 24
                        font.bold: true
                        leftPadding: 12
                    }
                }

                TextField {
                    id: searchField
                    visible: root.searchOpen
                    x: 40
                    width: 420
                    height: 40
                    placeholderText: "Filter movies, shows, videos, photos, music..."
                    color: "#ffffff"
                    background: Rectangle {
                        color: "#1c1c1c"
                        radius: 8
                        border.color: searchField.activeFocus ? "#ffffff" : "#444444"
                        border.width: 2
                    }
                    onTextChanged: {
                        root.searchQuery = text;
                        root.currentRow = root.filteredRows().length > 0 ? 1 : 0;
                        root.currentCol = 0;
                    }
                    Keys.onEscapePressed: {
                        root.handleAction("BACK");
                    }
                    Keys.onDownPressed: {
                        navFocusScope.forceActiveFocus();
                        root.handleAction("DOWN");
                    }
                }

                // Spotlight Strip + Side Info Panel
                Row {
                    x: 40
                    topPadding: 10
                    bottomPadding: 22
                    spacing: 18

                    Repeater {
                        model: root.spotlightData
                        delegate: Rectangle {
                            property bool isFocused: root.focusZone === "CONTENT" && root.currentRow === 0 && root.currentCol === index
                            width: 340
                            height: 196
                            radius: 6
                            color: modelData.color || "#294c60"
                            border.color: isFocused ? "#ffffff" : "transparent"
                            border.width: isFocused ? 3 : 0
                            scale: isFocused ? 1.03 : 1.0
                            Behavior on scale { NumberAnimation { duration: 140 } }

                            Image {
                                anchors.fill: parent
                                source: modelData.backdropUrl || ""
                                fillMode: Image.PreserveAspectCrop
                                visible: source.toString().length > 0
                            }

                            Rectangle {
                                anchors.fill: parent
                                color: "#66000000"
                            }

                            Text {
                                anchors.top: parent.top
                                anchors.left: parent.left
                                anchors.margins: 10
                                text: modelData.kicker || "SPOTLIGHT"
                                color: "#ffffff"
                                font.pixelSize: 11
                                font.bold: true
                            }

                            Text {
                                anchors.bottom: parent.bottom
                                anchors.left: parent.left
                                anchors.margins: 14
                                text: modelData.name || ""
                                color: "#ffffff"
                                font.pixelSize: 16
                                font.bold: true
                            }
                        }
                    }

                    Rectangle {
                        width: 440
                        height: 196
                        radius: 6
                        color: "#c8dce6"

                        Column {
                            anchors.fill: parent
                            anchors.margins: 18
                            spacing: 5

                            Text {
                                text: root.focusedItem().kicker || "SELECTED"
                                color: "#E50914"
                                font.pixelSize: 11
                                font.bold: true
                            }
                            Text {
                                text: root.focusedItem().name || ""
                                color: "#0e171d"
                                font.pixelSize: 26
                                font.bold: true
                                elide: Text.ElideRight
                                width: parent.width
                            }
                            Text {
                                text: root.focusedItem().meta || ""
                                color: "#263844"
                                font.pixelSize: 12
                                font.bold: true
                            }
                            Text {
                                text: root.focusedItem().tags || ""
                                color: "#1f4e68"
                                font.pixelSize: 12
                                font.bold: true
                            }
                            Text {
                                text: root.focusedItem().desc || ""
                                color: "#1d2b34"
                                font.pixelSize: 13
                                wrapMode: Text.WordWrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                                width: parent.width
                            }
                        }
                    }
                }

                // Poster Rows
                Repeater {
                    model: root.filteredRows()
                    delegate: Column {
                        property int rIdx: index + 1
                        width: contentCol.width
                        spacing: 10
                        bottomPadding: 20

                        Text {
                            x: 40
                            text: modelData.title
                            color: "#ffffff"
                            font.pixelSize: 20
                            font.bold: true
                        }

                        ListView {
                            width: parent.width
                            height: 235
                            orientation: ListView.Horizontal
                            spacing: 14
                            leftMargin: 40
                            rightMargin: 40
                            clip: true
                            model: modelData.items
                            currentIndex: root.currentRow === rIdx ? root.currentCol : 0
                            highlightFollowsCurrentItem: true

                            delegate: Rectangle {
                                property bool isFocused: root.focusZone === "CONTENT" && root.currentRow === rIdx && root.currentCol === index
                                width: 154
                                height: 224
                                radius: 6
                                color: modelData.color || "#222222"
                                border.color: isFocused ? "#ffffff" : "transparent"
                                border.width: isFocused ? 3 : 0
                                scale: isFocused ? 1.06 : 1.0
                                Behavior on scale { NumberAnimation { duration: 140 } }

                                Image {
                                    anchors.fill: parent
                                    source: modelData.posterUrl || modelData.filePath || ""
                                    fillMode: Image.PreserveAspectCrop
                                    visible: source.toString().length > 0
                                }

                                Rectangle {
                                    anchors.bottom: parent.bottom
                                    width: parent.width
                                    height: 68
                                    color: "#cc000000"
                                }

                                Column {
                                    anchors.bottom: parent.bottom
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.margins: 10
                                    spacing: 2

                                    Text {
                                        text: modelData.name || ""
                                        color: "#ffffff"
                                        font.pixelSize: 13
                                        font.bold: true
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                    Text {
                                        text: modelData.meta || ""
                                        color: "#dddddd"
                                        font.pixelSize: 11
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Bottom Mini Music Bar
        Rectangle {
            id: musicBar
            anchors.bottom: parent.bottom
            width: parent.width
            height: 48
            color: "#090909"
            border.color: "#222222"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 88
                anchors.rightMargin: 36
                spacing: 12

                Rectangle {
                    width: 10; height: 10; radius: 5
                    color: root.musicPlaying ? "#1db954" : "#666666"
                }
                Text {
                    text: root.musicPlaying ? "mpv Playback Active (X / M to pause)" : "mpv Playback Paused (X / M to toggle)"
                    color: "#e6e6e6"
                    font.pixelSize: 13
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: "WASD/Arrows: Move • /: Search • 1-6: Rail • Enter/A: Open • Esc/B: Back"
                    color: "#888888"
                    font.pixelSize: 12
                }
            }
        }

        // Info / Trailer Modal
        Rectangle {
            anchors.fill: parent
            visible: root.modalOpen
            color: "#dd000000"
            z: 50

            Rectangle {
                width: 600
                height: 290
                radius: 12
                color: "#1b1b1b"
                border.color: "#444444"
                anchors.centerIn: parent

                Column {
                    anchors.centerIn: parent
                    width: 530
                    spacing: 10

                    Text {
                        text: root.focusedItem().name || ""
                        color: "#ffffff"
                        font.pixelSize: 28
                        font.bold: true
                    }
                    Text {
                        text: root.focusedItem().meta || ""
                        color: "#E50914"
                        font.pixelSize: 14
                        font.bold: true
                    }
                    Text {
                        text: root.focusedItem().desc || ""
                        color: "#cccccc"
                        font.pixelSize: 14
                        wrapMode: Text.WordWrap
                        maximumLineCount: 4
                        width: parent.width
                    }
                    Text {
                        text: root.focusedItem().trailerYtId
                              ? "Trailer launched in YouTube player window. Press Esc or B to close."
                              : "No YouTube trailer available for this item. Press Esc or B to close."
                        color: "#999999"
                        font.pixelSize: 12
                        topPadding: 8
                    }
                }
            }
        }

        // Full-Screen Home Photos Viewer
        Rectangle {
            id: photoViewerOverlay
            anchors.fill: parent
            visible: root.photoViewerOpen && root.homePhotosData.length > 0
            color: "#000000"
            z: 60

            property var currentPhoto: (root.homePhotosData && root.homePhotosData.length > 0)
                ? root.homePhotosData[Math.min(root.photoIndex, root.homePhotosData.length - 1)]
                : ({})

            Image {
                anchors.fill: parent
                anchors.margins: 24
                source: photoViewerOverlay.currentPhoto.filePath || ""
                fillMode: Image.PreserveAspectFit
                asynchronous: true
            }

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 64
                color: "#cc000000"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 36
                    anchors.rightMargin: 36

                    Text {
                        text: (photoViewerOverlay.currentPhoto.name || "Photo") +
                              "  (" + (root.photoIndex + 1) + " / " + root.homePhotosData.length + ")"
                        color: "#ffffff"
                        font.pixelSize: 16
                        font.bold: true
                    }

                    Item { Layout.fillWidth: true }

                    Text {
                        text: "Left / Right: Prev / Next Photo   •   B / Esc / A: Exit Viewer"
                        color: "#cccccc"
                        font.pixelSize: 13
                    }
                }
            }
        }
    }
}
