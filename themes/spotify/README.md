# Let Monochrome · Spotify

[Скачать ZIP](dist/Let-Spicetify.zip) для десктопного Spotify с уже настроенным Spicetify.
Серебристая кнопка Play, тёмная панель с таймкодами, скруглённые обложки, карточки и меню,
подсветка выбранного трека. Не перекрашивает обложки и видео. Только CSS и `color.ini`, без JS.

1. Запиши текущие `current_theme`, `color_scheme`, `inject_css` и `replace_colors` из `spicetify config`.
2. Распакуй папку **Let** из ZIP в каталог **Themes** рядом с конфигом Spicetify
   (`spicetify -c` показывает путь к файлу). На Linux обычно `~/.config/spicetify/Themes/Let/`.
   Должны получиться `Let/color.ini` и `Let/user.css` без дополнительной вложенной папки.
3. Выполни:

```sh
spicetify config current_theme Let color_scheme Monochrome inject_css 1 replace_colors 1
spicetify apply
```

Для возврата укажи прежнюю тему и параметры, повтори `spicetify apply`. Тема не для веб-плеера.
Сборка: `python3 themes/spotify/build.py`. После обновления Spotify проверь библиотеку,
поиск, треклист, плеер, меню и контраст активной кнопки: селекторы клиента меняются.
