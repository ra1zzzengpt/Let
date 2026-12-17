# Let Watchfaces

## Let Bubble Arcs 1.4

![Let Bubble Arcs](bubble/src/main/res/drawable/preview.png)

[Скачать Let Bubble Arcs 1.4](dist/Let-Bubble-Arcs-1.4.apk) · Wear OS 4+.
Четыре редактируемых поля идут по окружности, ещё два — слева и справа.
Крупные наклонные цифры увеличены со 172 до 186 единиц. В AOD остаются
приглушённое время и шесть полей с тонкими контурами вместо заливки.

**Установка:** [Wear Installer 2](../../README.md#на-часы-wear-installer-2).
Выбери **Let Bubble Arcs** и настрой поля. Это отдельный пакет
`dev.homelet.watchface.arcs`, так как ключ [Homelet Bubble 1.2](dist/Homelet-Bubble-1.2.apk)
на этой машине отсутствует. Удалять старый циферблат не нужно. Для установки
поверх предыдущего **Pixel** используй [Let Pixel 1.4](dist/Let-Pixel-1.4.apk).
Оба новых APK прошли официальный валидатор WFF 1 и проверку подписей.
Превью — макеты с примерными данными, не снимки с часов.

### Что изменилось в 1.4

Оба APK обновляют соответствующие выпуски 1.3 без смены пакета и подписи.
Линии по краям стали тоньше (8 вместо 40), но область нажатия осталась шириной
42 единицы. Подписи теперь отдельные, с поворотом по касательной вместо
`TextCircular`. Для `RANGED_VALUE` линия показывает прогресс. Цифры времени
и два боковых поля не менялись.

### Сборка Bubble Arcs

Исходники `bubble/` общие. Вариант `arcs` собирается отдельным ключом
в `signing/arcs/`. Вариант `bubble` оставлен для исходного ключа
`signing/bubble/` и пакета `dev.homelet.watchface.bubble`. Ключи не входят в Git.

```sh
python3 apps/watchface/build.py --variant arcs --offline --validator /path/to/wff-validator.jar
python3 apps/watchface/tools/check_bubble_layout.py
python3 apps/watchface/tools/bubble_preview.py
python3 apps/watchface/tools/bubble_preview.py --ambient --output /tmp/bubble-ambient.png
```

Проверка геометрии и превью требуют Pillow. Проверка перебирает 1440 минут
в обоих форматах времени (2880 комбинаций), вычисляет выражения из XML,
проверяет повёрнутые цифры с контурами, границы круглого экрана и шесть
непересекающихся областей нажатия. Официальный WFF validator проверяет XML;
сборка проверяет подпись, zipalign и отсутствие DEX. Это не заменяет проверку
на часах: отдельно проверь читаемость, AOD и выбранные источники данных.

Шрифт **Let Bubble** — переименованное числовое подмножество Google Sans Flex
(wght 900, wdth 100, opsz 144, ROND 0). Цифры остаются векторными.
Для повторной генерации нужен fonttools и исходный файл из [FONT-LICENSE.md](FONT-LICENSE.md):

```sh
python3 apps/watchface/tools/pixel_round_font.py /path/to/GoogleSansFlex.ttf --bubble
```

## Let Stretch · Pixel Watch

![Design preview](app/src/main/res/drawable/preview.png)

Циферблат с крупным вытянутым временем `HH:mm` и шестью настраиваемыми
complications: по три слева и справа. Чёрный фон, белый Let Display,
12/24-часовой формат и часовой пояс следуют настройкам часов. В always-on
боковые поля скрыты, время приглушено. Превью выше — макет с примерными данными,
не скриншот с устройства; иконки и подписи зависят от выбранного источника.

[Скачать Homelet-Stretch-1.0.apk](dist/Homelet-Stretch-1.0.apk).
Это отдельный APK для часов, не для телефона. Пакет `dev.homelet.watchface`.
Используется resource-only Watch Face Format 1 (Wear OS 4+), без фонового сервиса,
сетевых запросов и собственного опроса датчиков. Предназначен для Pixel Watch 4;
на физических часах и эмуляторе пока не проверен.

## Установка на часы

ПК и часы подключи к одной Wi-Fi сети. На часах включи режим разработчика
(несколько нажатий по номеру сборки в сведениях о ПО), затем ADB debugging и
Wireless debugging. В беспроводной отладке выбери сопряжение по коду.

На Arch для команды adb нужен пакет `android-tools`. Выполни из корня репозитория:

```sh
adb pair WATCH_IP:PAIRING_PORT
# Введи код с часов. Порт подключения отличается от порта сопряжения:
adb connect WATCH_IP:DEBUG_PORT
adb -s WATCH_IP:DEBUG_PORT install -r apps/watchface/dist/Homelet-Stretch-1.0.apk
```

IP и оба порта бери с экрана часов. После установки удерживай текущий циферблат,
открой добавление циферблата и выбери **Let Stretch**. Затем **Изменить** →
выбери одно из шести полей. После установки беспроводную отладку можно выключить.

Каждое поле поддерживает короткий текст, значение диапазона и монохромную иконку.
Можно назначить доступные на часах источники: погоду, батарею, шаги, пульс,
дату или ярлык приложения. Список зависит от установленных приложений и их
поддержки этих типов complications. Можно выбрать «Пусто».
Начальные источники: батарея / шаги / дата слева, пульс / восход-закат / день
недели справа. Если источник недоступен или требует разрешения, выбери его
в редакторе и выдай разрешение либо замени другим. Нажатия обрабатывает Wear OS
через действие выбранного источника.

## Сборка и проверки

```sh
python3 apps/watchface/build.py --offline
python3 apps/watchface/tools/check_layout.py
```

Сборка использует SDK-helper из `apps/devwidgets/build.py`, JDK и Android SDK 35.
Без `--offline` недостающие Android-инструменты скачиваются. Не удаляй локальный
каталог `signing/`: ключ нужен для установки обновлений поверх текущей версии.
Он исключён из Git. Для следующего релиза увеличь versionCode/versionName
в манифесте; имя APK сборщик формирует автоматически.

Для проверки официальной схемой Google:

```sh
python3 apps/watchface/build.py --offline --validator /path/to/wff-validator.jar
```

Проверено: официальный WFF validator (версия формата 1), сборка aapt2,
подпись APK, zipalign, отсутствие DEX, геометрия всех 1440 вариантов времени
и шести полей относительно круглого экрана. Проверка геометрии и генератор
макета требуют Pillow; обычная сборка — нет. Проверки не заменяют тестирование
на часах: остаются рендеринг шрифта, AOD и реальные источники complications.

Документация: [Watch Face Format](https://developer.android.com/training/wearables/wff/setup),
[complications](https://developer.android.com/training/wearables/wff/complications),
[Wi-Fi debugging](https://developer.android.com/training/wearables/get-started/debugging),
[официальный валидатор](https://github.com/google/watchface/releases).

Шрифт: [атрибуция](FONT-LICENSE.md), [SIL OFL](app/src/main/res/raw/inter_license.txt).

## Let Pixel — второй вариант

![Pixel design preview](pixel/src/main/res/drawable/preview.png)

[Скачать Let Pixel 1.4](dist/Let-Pixel-1.4.apk) · пакет `dev.homelet.watchface.pixel`.
Устанавливается поверх [Pixel 1.2](dist/Homelet-Pixel-1.2.apk) с той же подписью.
Часы и минуты в две строки увеличены с 180 до 192 единиц. Четыре угловых
поля теперь следуют закруглённым дугам экрана: подпись, иконка и
область нажатия. По одному фигурному полю остаётся слева и справа от времени.
Все шесть ID и стандартные источники сохранены. В AOD остаётся только время.
Исходный Let Stretch не меняется.

Установка через уже сопряжённый Wear Installer 2: Custom APK → выбрать новый
APK → Install. На часах добавь Let Pixel и настрой поля.

```sh
python3 apps/watchface/build.py --variant pixel --offline --validator /path/to/wff-validator.jar
python3 apps/watchface/tools/pixel_preview.py
```

Проверены WFF, подпись, отсутствие кода, все 1440 комбинаций времени и отсутствие
перекрытий шести увеличенных слотов. Превью — макет, на физических часах новый
вариант пока не проверен. Для повторной генерации шрифта:
`python3 apps/watchface/tools/pixel_round_font.py /path/to/GoogleSansFlex.ttf`.
Точная версия исходного шрифта указана в FONT-LICENSE.md.
