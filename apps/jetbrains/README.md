# Let · JetBrains

Плагины для локальных IDE на IntelliJ Platform. Первые пять требуют **2026.2+** (build 262), Docker Build и License Header — **2025.3+** (build 253).
Скачай ZIP выбранного плагина из его `dist/`, не распаковывай. В IDE открой
**Settings → Plugins → ⚙ → Install Plugin from Disk…**, выбери ZIP и перезапусти IDE,
если она попросит. Отключение и удаление — в Installed. Все семь плагинов устанавливаются независимо.

| Плагин | Возможности | Готовый ZIP |
| --- | --- | --- |
| [Let Icons](icons/README.md) | 32 значка файлов и каталогов, светлый и тёмный варианты | [Скачать](icons/dist/let-icons-1.0.0.zip) |
| [Let Screenshot](screenshot/README.md) | Выделенный код с подсветкой → PNG или буфер обмена | [Скачать](screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Project Tree](project-tree/README.md) | Дерево каталогов в Markdown или тексте | [Скачать](project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let Code Replay](code-replay/README.md) | MP4 из выделения, всего проекта или истории Git | [Скачать](code-replay/dist/let-code-replay-2.1.0.zip) |
| [Let Commit Cards](commit-cards/README.md) | Карточка коммита с локальной статистикой | [Скачать](commit-cards/dist/let-commit-cards-1.0.0.zip) |
| [Docker Build](docker-build/README.md) | Сборка и отправка Docker-образов | [Скачать](docker-build/dist/docker-build-1.1.0.zip) |
| [License Header](license-header/README.md) | Лицензионные заголовки исходников | [Скачать](license-header/dist/license-header-1.0.0.zip) |

Команды доступны в **Tools** или через **Find Action**. Let Icons работает автоматически.
Code Replay экспортирует MP4 через `ffmpeg`. Для истории и Commit Cards нужен локальный `git` в PATH. Друг от друга плагины не зависят.

## Сборка

Docker Build и License Header — отдельные Gradle-проекты. В каталоге каждого запускай
`./gradlew buildPlugin` с JDK 21. Сборщик ниже относится к остальным пяти плагинам.

### Сборка без сети

```sh
cd apps/jetbrains
export IDE_HOME=/path/to/CLion  # каталог с lib и jbr, в macOS — Contents
python3 build.py icons          # или без аргументов для всех пяти плагинов
```

Сборщик использует `javac` из `JAVA_HOME`, `--jdk` или поставки IDE, Java 21+ и Python 3.10+.
Собирает только исходники плагина и выбранные общие классы, запускает тесты с `-ea`,
проверяет XML и точки входа, создаёт ZIP и SHA256SUMS. Библиотеки IDE в ZIP не входят.
Сборка не меняет профиль IDE. Для ручной проверки используй отдельный профиль.
