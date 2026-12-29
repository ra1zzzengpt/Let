# Let · JetBrains

Плагины для локальных IDE на IntelliJ Platform. Первые пятнадцать требуют **2026.2+** (build 262), Docker Build и License Header — **2025.3+** (build 253).
Скачай ZIP выбранного плагина из его `dist/`, не распаковывай. В IDE открой
**Settings → Plugins → ⚙ → Install Plugin from Disk…**, выбери ZIP и перезапусти IDE,
если она попросит. Отключение и удаление — в Installed. Все семнадцать плагинов устанавливаются независимо.

| Плагин | Возможности | Готовый ZIP |
| --- | --- | --- |
| [Let Project Map](project-map/README.md) | Глобальный и локальный графы до 6 000 файлов, спираль и PNG | [Скачать](project-map/dist/let-project-map-2.0.0.zip) |
| [Let Database Map](database-map/README.md) | Чёрно-белая ER-диаграмма Database Tools для CLion и RustRover: таблицы, связи полей, поиск и PNG | [Скачать](database-map/dist/let-database-map-1.0.1.zip) |
| [Let Code Poster](code-poster/README.md) | Вертикальный постер 2400×3200 из исходников папки или проекта | [Скачать](code-poster/dist/let-code-poster-1.0.0.zip) |
| [Let File Size](file-size/README.md) | Размеры файлов и папок в Project | [Скачать](file-size/dist/let-file-size-1.0.0.zip) |
| [Let File Modified](file-modified/README.md) | Дата изменения по ПКМ на файле или вкладке, копирование по клику | [Скачать](file-modified/dist/let-file-modified-1.0.0.zip) |
| [Code Pet](code-pet/README.md) | Тукс, Codex, Clawd и DeepSeek — до пяти питомцев на проект. Реагируют на сборку, запуск, отладку и коммиты. Меню в строке состояния | [Скачать](code-pet/dist/let-code-pet-2.8.0.zip) |
| [Let Icons](icons/README.md) | Штатные иконки файлов и каталогов IDE в оттенках серого | [Скачать](icons/dist/let-icons-2.0.0.zip) |
| [Let Screenshot](screenshot/README.md) | Выделенный код с подсветкой → PNG или буфер обмена | [Скачать](screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Project Tree](project-tree/README.md) | Дерево каталогов в Markdown или тексте | [Скачать](project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let Code Replay](code-replay/README.md) | MP4 из выделения, всего проекта или истории Git | [Скачать](code-replay/dist/let-code-replay-2.3.0.zip) |
| [Let Commit Cards](commit-cards/README.md) | Карточка коммита с локальной статистикой | [Скачать](commit-cards/dist/let-commit-cards-1.0.0.zip) |
| [Let Git Galaxy](git-galaxy/README.md) | Карта истории Git: ветки, слияния, авторы, поиск и копирование SHA | [Скачать](git-galaxy/dist/let-git-galaxy-1.0.0.zip) |
| [Let Port Manager](port-manager/README.md) | Рядом с Docker Build: локальные порты, PID и каталоги проектов, Linux с iproute2 | [Скачать](port-manager/dist/let-port-manager-1.0.0.zip) |
| [Let Build Monitor](build-monitor/README.md) | View → Tool Windows: длительность, самый долгий этап и история 100 сборок и синхронизаций IDE | [Скачать](build-monitor/dist/let-build-monitor-1.0.2.zip) |
| [Let Minimap](minimap/README.md) | Миниатюра кода в стиле VS Code: микросимволы, масштаб (`Ctrl+колесо`) и растягивание за уголок/край | [Скачать](minimap/dist/let-minimap-2.0.0.zip) |
| [Docker Build](docker-build/README.md) | Выбор Dockerfile в проекте, сборка и отправка образа | [Скачать](docker-build/dist/docker-build-1.3.0.zip) |
| [License Header](license-header/README.md) | Лицензионные заголовки исходников | [Скачать](license-header/dist/license-header-1.0.0.zip) |

**В Let v3.1.0:** для обновления Project Map установи ZIP 2.0.0 поверх прежней версии. Переключатель **Graph / Spiral** возвращает прежнюю раскладку. Git Galaxy открывается из **Tools**, Port Manager — из группы **Run** или **Tools** (Docker Build не требуется). **View → Tool Windows → Let Build Monitor** показывает события Build, Sync и нативных сборок CLion, но не команды обычного терминала. Нужен модуль Language.

Let File Modified появляется по ПКМ на файле или вкладке, а меню Code Pet открывается по клику на пингвина в строке состояния.
Остальные команды ищи в **Tools** или через **Find Action**. Let Icons и Let File Size работают автоматически.
Code Replay экспортирует MP4 через `ffmpeg`. Для истории, Git Galaxy и Commit Cards нужен локальный `git` в PATH. Друг от друга плагины не зависят.

## Сборка

Docker Build и License Header — отдельные Gradle-проекты. В каталоге каждого запускай
`./gradlew buildPlugin` с JDK 21. Сборщик ниже относится к остальным пятнадцати плагинам.

### Сборка без сети

```sh
cd apps/jetbrains
export IDE_HOME=/path/to/CLion  # каталог с lib и jbr, в macOS — Contents
python3 build.py project-map database-map git-galaxy port-manager build-monitor
python3 build.py                # все 15 плагинов без Gradle
```

Для Database Map нужен SDK с **Database Tools and SQL** и JDK, совместимый с SDK (для 2026.2.4 — JDK 25+, например `--jdk "$IDE_HOME/jbr"`).

Для компиляции Build Monitor и Code Pet используй SDK CLion или RustRover с `intellij.cidr.runner` из Native Debugger. Для запуска в других IDE эта зависимость необязательна.

Сборщик использует `javac` из `JAVA_HOME`, `--jdk` или поставки IDE, Java 21+ и Python 3.10+.
Собирает только исходники плагина и выбранные общие классы, запускает тесты с `-ea`,
проверяет XML и точки входа, создаёт ZIP и SHA256SUMS. Библиотеки IDE в ZIP не входят.
Сборка не меняет профиль IDE. Для ручной проверки используй отдельный профиль.
