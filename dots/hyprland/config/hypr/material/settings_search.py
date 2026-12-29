"""One ordered page index for the Settings sidebar and search results."""
GROUPS = {
    'Desktop': [
        ('appearance', 'Appearance', 'Color palette and wallpaper', 'цвет цвета тема темы обои оформление фон видео video mpvpaper palette wallpaper бордовый бардовый burgundy copper lagoon indigo plum lime'),
        ('widgets', 'Desktop widgets', 'Add, move and resize desktop widgets', 'виджет виджеты рабочий стол календарь часы музыка температура график сети widget desktop analog clock music player network graph system uptime gpu temperature'),
        ('lockscreen', 'Lock screen', 'Lock animations, idle timer and lock screen widgets', 'блокировка блокировки замок замочек ворота анимация анимации caelestia сон таймер экран lock unlock animation gates timeout widgets'),
        ('waybar', 'Waybar', 'Panel position, modules, workspace icons and layout', 'панель вейбар перетаскивание миниатюра предпросмотр вертикальная drag drop preview vertical позиция сверху снизу слева справа микрофон microphone fifine иконки рабочие столы обзор воркспейсы воркспейсов перенос окон группы пространств изолированные пространства spaces workspace groups workspace overview workspaces modules icons position top bottom left right'),
        ('dock', 'Dock', 'Application dock, auto-hide and pinned apps', 'док докбар панель приложений закрепленные приложения автоскрытие dock taskbar pinned autohide intellihide floating edge serpantinum'),
        ('quick_actions', 'Quick Actions', 'Edge-hover scratchpad for notes, drawing, tasks and math', 'быстрые действия заметки рисование доска холст край экрана наведение ховер задачи калькулятор notes draw sketchpad canvas edge hover serpantinum tasks calc'),
    ],
    'System': [
        ('displays', 'Displays', 'Arrange, rotate, refresh rate, resolution and scale', 'экран монитор мониторы масштаб разрешение герцовка частота поворот вращение курсор расположение vrr displays monitors scale resolution refresh rate rotation transform arrangement'),
        ('system', 'Sounds & motion', 'Typing, button sounds and animations', 'система анимация анимации эффекты волна звук звуки печать печати нажатия громкость кнопки кнопок клики sound volume typing click button sfx serpantinum wav custom щелчок свой'),
        ('activity', 'App activity', 'Track time in focused apps and locate the history database', 'статистика активность приложений учёт отслеживание время хранение история папка путь данные tracking database path screen time usage privacy'),
        ('update', 'Update', 'Pacman, AUR, Pixel & Watch updaters', 'обновления пакеты arch yay paru checkupdates pixel updater watch wear os watchface bubble arcs android apk usb wifi adb letwidgets let island телефон пиксель часы циферблат'),
        ('backups', 'Backups', 'Create a local archive of desktop preferences', 'копия резервное копирование бэкап архив zip backup'),
    ],
    'Input': [
        ('input', 'Keyboard & touchpad', 'Input languages, layout switching, taps and scrolling', 'клавиатура раскладка язык языки ввод тачпад прокрутка touchpad keyboard'),
        ('mouse', 'Mouse', 'Pointer, scrolling and button shortcuts', 'мышь мышка мыши ускорение чувствительность кнопки колесо бинды attack shark r5 ultra mouse speed sensitivity acceleration'),
        ('keybinds', 'Shortcuts', 'Add and edit keyboard shortcuts', 'клавиши клавиш сочетания бинды горячие shortcuts keyboard keybinds keychron q11'),
    ],
    'Services': [
        ('weather', 'Weather', 'Location for weather widgets', 'погода город температура location coordinates'),
        ('github', 'GitHub', 'Username and contribution activity', 'гитхаб коммит аккаунт commits contribution username'),
        ('server', 'Server', 'SSH host, port and monitoring agent', 'сервер подключение хост порт ssh agent monitoring'),
        ('dev', 'Dev session', 'Applications for your development session', 'разработка приложения сессия запуск свои applications commands'),
        ('ai', 'AI Chat', 'DeepSeek Flash chat and shared API key', 'ии чат нейросеть дипсик deepseek flash ai chat api ключ картинки фото super+z super z'),
        ('translator', 'Translator', 'Translation service, languages and DeepSeek API key', 'перевод перевода переводов переводчик переводить перевести google deepseek api ключ язык языки language languages translate translator super+x super x shortcut hotkey'),
    ],
    'About': [
        ('about_system', 'About System', 'Hardware overview and interactive 3D models', 'о системе система железо характеристики видеокарта процессор память плата накопитель gpu cpu ram ssd hdd nvme motherboard rtx 5060 i5 12400f gigabyte h610m xpg ноутбук huawei flmh-xx intel core ultra 7 155h arc lpddr pcie-411-1tb-b system hardware specs about system'),
        ('about', 'About', 'Let desktop version, updates and configuration files', 'о программе версия информация дотсы обновить обновление обновления релиз изменения changelog commits release dots sddm вход'),
    ],
}

GROUP_META = {
    'Desktop': ('appearance', 'Theme, widgets & panel'),
    'System': ('displays', 'Displays, sound & updates'),
    'Input': ('input', 'Keyboard, mouse & keys'),
    'Services': ('server', 'Weather, GitHub, translation & AI'),
    'About': ('about', 'Hardware & Let version'),
}


def group_of(page_key):
    for group, pages in GROUPS.items():
        if any(item[0] == page_key for item in pages):
            return group
    return None


def page_title(page_key):
    for pages in GROUPS.values():
        for item in pages:
            if item[0] == page_key:
                return item[1]
    return ''


def search(query):
    words = query.casefold().split()
    if not words:
        return []
    return [item for pages in GROUPS.values() for item in pages
            if all(word in ' '.join(item).casefold() for word in words)]
