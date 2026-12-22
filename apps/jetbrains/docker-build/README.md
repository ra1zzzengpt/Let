# Docker Build

Плагин для JetBrains IDE: добавляет на главную панель инструментов рядом с
кнопками **Run** и **Build** кнопку с логотипом Docker.

Плагин работает в IntelliJ IDEA, CLion, RustRover, PyCharm, GoLand, WebStorm,
DataGrip и других IDE на платформе IntelliJ 2025.3 и новее (сборка 253+).

## Что умеет

- Кнопка **Docker Build** рядом с **Run** / **Build** на главной панели
  инструментов (поддерживается как New UI, так и классический toolbar) и в меню
  **Tools**.
- Кнопка активна, если в корне проекта или в проиндексированных IDE папках
  есть файл с именем `Dockerfile`.
- Если файл один, плагин выбирает его автоматически. Если их несколько,
  в диалоге сборки появляется список путей, например `Dockerfile`,
  `services/api/Dockerfile` и `services/web/Dockerfile`. Корневой файл идёт первым.
- При нажатии открывает диалог, в котором можно задать тег образа, включить или
  выключить `sudo` и включить пуш после успешной сборки:
  - тег можно оставить пустым — тогда выполнится обычный `sudo docker build .`;
  - с тегом выполняется `sudo docker build -t <тег> .`;
  - если выключить `sudo`, команды выполняются без него
    (`docker build -t <тег> .`);
  - с включённым пушем команда дополняется через `&&`, поэтому образ
    отправляется только при успешной сборке:
    `sudo docker build -t <тег> . && sudo docker push <тег>`.
- По умолчанию плагин запускает сборку во встроенном **Terminal** в папке
  выбранного `Dockerfile`. Эта папка служит контекстом сборки (`.`).
- Включите **Build from project root**, если `COPY` или `ADD` нужны файлы
  из других папок проекта. Терминал откроется в корне проекта, а плагин
  подставит путь к выбранному файлу после `-f`, например:
  `docker build -f services/api/Dockerfile -t api:dev .`.
  Для корневого `Dockerfile` флаг `-f` не нужен.
- Последний использованный тег и состояние переключателей сохраняются для проекта.

## Сборка

Нужен JDK 21. Gradle скачается через wrapper.

```sh
cd apps/jetbrains/docker-build
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew build
```

Готовый архив плагина:

```text
build/distributions/docker-build-1.3.0.zip
```

Текущая собранная версия лежит в `dist/docker-build-1.3.0.zip`, рядом
`SHA256SUMS` для проверки.

Запуск тестов:

```sh
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew test
```

## Установка

1. Откройте **Settings → Plugins**.
2. Нажмите шестерёнку → **Install Plugin from Disk...**.
3. Выберите `dist/docker-build-1.3.0.zip` (или свежую сборку из
   `build/distributions/`).
4. Перезапустите IDE.

Если кнопки не видно на панели, включите её через **Customize Toolbar** или
воспользуйтесь меню **Tools → Docker Build**.

## Структура

```text
src/main/kotlin/dev/homelet/dockerbuild/
  DockerBuildAction.kt       кнопка панели инструментов и запуск в Terminal
  DockerBuildDialog.kt       выбор Dockerfile, тега и параметров сборки
  DockerBuildCommand.kt      сборка команды build/push и проверка тега
  DockerProjectDetector.kt   поиск Dockerfile в проекте
```

Участие в разработке плагина отражено в [CONTRIBUTORS.md](CONTRIBUTORS.md).
