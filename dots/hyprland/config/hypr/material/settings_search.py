"""One ordered page index for the Settings sidebar and search results."""
GROUPS = {
    'Desktop': [
        ('appearance', 'Appearance', 'Color palette and wallpaper', 'цвет цвета тема темы обои оформление фон видео video mpvpaper palette wallpaper бордовый бардовый burgundy copper lagoon indigo plum lime'),
        ('widgets', 'Desktop widgets', 'Add, move and resize desktop widgets', 'виджет виджеты рабочий стол календарь часы музыка температура график сети widget desktop analog clock music player network graph system uptime gpu temperature'),
        ('lockscreen', 'Lock screen', 'Idle lock timer and lock screen widgets', 'блокировка блокировки замок сон таймер экран lock timeout widgets'),
        ('waybar', 'Waybar', 'Panel modules, workspace icons and layout', 'панель вейбар микрофон microphone fifine иконки рабочие столы workspaces modules icons'),
    ],
    'System': [
        ('update', 'Update', 'Available Pacman and AUR packages', 'обновления пакеты arch yay paru checkupdates'),
        ('backups', 'Backups', 'Create a local archive of desktop preferences', 'копия резервное копирование бэкап архив zip backup'),
        ('displays', 'Displays', 'Scaling for each monitor', 'экран монитор масштаб разрешение scale resolution'),
        ('system', 'Sounds & motion', 'Typing, button sounds and animations', 'система анимация анимации эффекты волна звук звуки печать печати нажатия громкость кнопки кнопок клики sound volume typing click button sfx serpantinum wav custom щелчок свой'),
        ('activity', 'App activity', 'Track time in focused apps and locate the history database', 'статистика активность приложений учёт отслеживание время хранение история папка путь данные tracking database path screen time usage privacy'),
        ('input', 'Keyboard & touchpad', 'Input languages, layout switching, taps and scrolling', 'клавиатура раскладка язык языки ввод тачпад прокрутка touchpad keyboard'),
        ('mouse', 'Mouse', 'Pointer, scrolling and button shortcuts', 'мышь мышка мыши ускорение чувствительность кнопки колесо бинды attack shark r5 ultra mouse speed sensitivity acceleration'),
        ('keybinds', 'Shortcuts', 'Add and edit keyboard shortcuts', 'клавиши клавиш сочетания бинды горячие shortcuts keyboard keybinds keychron q11'),
    ],
    'Services': [
        ('weather', 'Weather', 'Location for weather widgets', 'погода город температура location coordinates'),
        ('github', 'GitHub', 'Username and contribution activity', 'гитхаб коммит аккаунт commits contribution username'),
        ('server', 'Server', 'SSH host, port and monitoring agent', 'сервер подключение хост порт ssh agent monitoring'),
        ('dev', 'Dev session', 'Applications for your development session', 'разработка приложения сессия запуск свои applications commands'),
    ],
    '': [
        ('about_system', 'About System', 'Hardware overview and interactive 3D models', 'о системе система железо характеристики видеокарта процессор память плата накопитель gpu cpu ram ssd hdd nvme motherboard rtx 5060 i5 12400f gigabyte h610m xpg system hardware specs about system'),
        ('about', 'About', 'Let desktop version, updates and configuration files', 'о программе версия информация дотсы обновить обновление обновления релиз изменения changelog commits release dots sddm вход'),
    ],
}


def search(query):
    words = query.casefold().split()
    if not words:
        return []
    return [item for pages in GROUPS.values() for item in pages
            if all(word in ' '.join(item).casefold() for word in words)]
