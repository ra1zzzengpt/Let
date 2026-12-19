# Let · JetBrains

Независимые плагины для локальных IDE на IntelliJ Platform **2026.2+** (build 262).
Скачай ZIP выбранного плагина из его `dist/`, не распаковывай. В IDE открой
**Settings → Plugins → ⚙ → Install Plugin from Disk…**, выбери ZIP и перезапусти IDE,
если она попросит. Отключение и удаление — в Installed. Старые плагины Docker Build и
License Header устанавливаются отдельно и не требуются.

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
