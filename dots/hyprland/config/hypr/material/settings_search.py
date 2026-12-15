"""Search index for settings pages and the controls they contain."""
ITEMS = [
    ('appearance', 'Appearance', 'Colors, palette and wallpaper', 'цвет тема обои оформление фон palette wallpaper'),
    ('displays', 'Displays', 'Monitor arrangement and scaling', 'экран монитор масштаб разрешение scale resolution'),
    ('widgets', 'Desktop widgets', 'Add, move and resize desktop widgets', 'виджет рабочий стол календарь часы widget desktop'),
    ('lockscreen', 'Lock screen', 'Lock screen widgets and layout', 'блокировка замок lock widgets'),
    ('waybar', 'Waybar', 'Panel modules, workspace icons and layout', 'панель вейбар иконки рабочие столы workspaces modules icons'),
    ('github', 'GitHub', 'Username and contribution activity', 'гитхаб коммит аккаунт commits contribution username'),
    ('server', 'Server', 'SSH host, port and monitoring agent', 'сервер подключение хост порт ssh agent monitoring'),
    ('weather', 'Weather', 'Location and weather units', 'погода город температура location units'),
    ('dev', 'Dev session', 'Applications for your development session', 'разработка приложения сессия запуск свои applications commands'),
    ('keybinds', 'Keyboard shortcuts', 'Add and edit key bindings', 'клавиши сочетания бинды горячие shortcuts keyboard'),
    ('system', 'System', 'Animations, touchpad, typing and button sounds, idle locking', 'система анимация тачпад сон блокировка звук звуки печать клавиши громкость кнопки клики animations motion touchpad idle sound volume typing click button sfx'),
    ('about', 'About Let', 'About this desktop', 'о программе версия информация version'),
]


def search(query):
    words = query.casefold().split()
    return [item for item in ITEMS if all(word in ' '.join(item).casefold() for word in words)] if words else []
