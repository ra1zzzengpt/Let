# Let Bubble Arcs 1.5

![Let Bubble Arcs](bubble/src/main/res/drawable/preview.png)

[Скачать Let Bubble Arcs 1.5](dist/Let-Bubble-Arcs-1.5.apk) · Wear OS 4+.
Четыре редактируемых поля идут по окружности, ещё два — слева и справа.
Крупные наклонные цифры увеличены со 172 до 186 единиц. В AOD остаются
приглушённое время и шесть полей с тонкими контурами вместо заливки.

**Установка:** [Wear Installer 2](../../../README.md#on-your-phone-and-watch).
Выбери **Let Bubble Arcs** и настрой поля. Пакет `dev.homelet.watchface.arcs`.
Обновляется поверх Bubble Arcs 1.3 и 1.4 без смены пакета и подписи.
Превью — макет с примерными данными, не снимок с часов.

### Что изменилось в 1.5

Исправлена обрезка текста и значков в четырёх дугах. В Wear OS
[`BoundingArc`](https://developer.android.com/reference/wear-os/wff/complication/bounding)
задаёт внешний овал, а не осевую линию. При диаметре 442 и толщине маски 42
видимый диапазон радиусов — 179–221. Линия толщиной 8 осталась на радиусе 200.
Раскладка цифр и боковые поля не изменились.

### Сборка Bubble Arcs

Единственная версия — Bubble Arcs. Исходники в `bubble/`. Для выпуска
обновлений нужен исходный ключ `signing/arcs/`, который не входит в Git.
Сборка использует JDK и Android SDK 35 через `apps/android/letwidgets/build.py`.

```sh
python3 apps/wear-os/watchfaces/build.py --offline --validator /path/to/wff-validator.jar
python3 apps/wear-os/watchfaces/tools/check_bubble_layout.py
python3 apps/wear-os/watchfaces/tools/bubble_preview.py
python3 apps/wear-os/watchfaces/tools/bubble_preview.py --ambient --output /tmp/bubble-ambient.png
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
python3 apps/wear-os/watchfaces/tools/bubble_font.py /path/to/GoogleSansFlex.ttf
```

## Установка на часы

ПК и часы подключи к одной Wi-Fi сети. На часах включи режим разработчика
(несколько нажатий по номеру сборки в сведениях о ПО), затем ADB debugging и
Wireless debugging. В беспроводной отладке выбери сопряжение по коду.

На Arch для команды adb нужен пакет `android-tools`. Выполни из корня репозитория:

```sh
adb pair WATCH_IP:PAIRING_PORT
# Введи код с часов. Порт подключения отличается от порта сопряжения:
adb connect WATCH_IP:DEBUG_PORT
adb -s WATCH_IP:DEBUG_PORT install -r apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.5.apk
```

IP и оба порта бери с экрана часов. После установки удерживай текущий циферблат,
открой добавление циферблата и выбери **Let Bubble Arcs**. Затем **Изменить** →
выбери одно из шести полей. После установки беспроводную отладку можно выключить.

Каждое поле поддерживает короткий текст, значение диапазона и монохромную иконку.
Можно назначить доступные на часах источники: погоду, батарею, шаги, пульс,
дату или ярлык приложения. Список зависит от установленных приложений и их
поддержки этих типов complications. Можно выбрать «Пусто».
Начальные источники: батарея / шаги / дата слева, пульс / восход-закат / день
недели справа. Если источник недоступен или требует разрешения, выбери его
в редакторе и выдай разрешение либо замени другим. Нажатия обрабатывает Wear OS
через действие выбранного источника.

Документация: [Watch Face Format](https://developer.android.com/training/wearables/wff/setup),
[complications](https://developer.android.com/training/wearables/wff/complications),
[Wi-Fi debugging](https://developer.android.com/training/wearables/get-started/debugging),
[официальный валидатор](https://github.com/google/watchface/releases).
