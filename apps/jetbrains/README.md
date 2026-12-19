# Let · JetBrains

Независимые плагины для локальных IDE на IntelliJ Platform **2026.2+** (build 262).
Скачай ZIP выбранного плагина из его `dist/`, не распаковывай. В IDE открой
**Settings → Plugins → ⚙ → Install Plugin from Disk…**, выбери ZIP и перезапусти IDE,
если она попросит. Отключение и удаление — в Installed. Старые плагины Docker Build и
License Header устанавливаются отдельно и не требуются.

| Плагин | Возможности | Готовый ZIP |
| --- | --- | --- |
| [Let Icons](icons/README.md) | 32 значка файлов и каталогов, светлый и тёмный варианты | [Скачать](icons/dist/let-icons-1.0.0.zip) |
| [Let Screenshot](screenshot/README.md) | Выделенный код с подсветкой → PNG или буфер обмена | [Скачать](screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Project Tree](project-tree/README.md) | Дерево каталогов в Markdown или тексте | [Скачать](project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let Code Replay](code-replay/README.md) | Снимки файла и изменения проекта по истории Git | [Скачать](code-replay/dist/let-code-replay-1.0.0.zip) |
| [Let Commit Cards](commit-cards/README.md) | Карточка коммита с локальной статистикой | [Скачать](commit-cards/dist/let-commit-cards-1.0.0.zip) |

Команды доступны в **Tools** или через **Find Action**. Let Icons работает автоматически.
Для Code Replay и Commit Cards нужен локальный `git` в PATH. Друг от друга плагины не зависят.

## Сборка без сети

```sh
cd apps/jetbrains
export IDE_HOME=/path/to/CLion  # каталог с lib и jbr, в macOS — Contents
python3 build.py icons          # или без аргументов для всех плагинов
```

Сборщик использует `javac` из `JAVA_HOME`, `--jdk` или поставки IDE, Java 21+ и Python 3.10+.
Собирает только исходники плагина и выбранные общие классы, запускает тесты с `-ea`,
проверяет XML и точки входа, создаёт ZIP и SHA256SUMS. Библиотеки IDE в ZIP не входят.
Сборка не меняет профиль IDE. Для ручной проверки используй отдельный профиль.
