# Выпуск Let

Версия репозитория и дотсов — **v3.1.0**, предыдущий тег — `v3.0`. Версии плагинов, тем, LetWidgets и Bubble Arcs независимы. Не переименовывай их архивы в номер релиза Let.

## До публикации

1. Сверь изменения с `git log --oneline v3.0..HEAD`. Проверь [README](../README.md), [баннер](assets/let-hero.svg), [changelog](../changelog.md) и [каталог плагинов](../apps/jetbrains/README.md). Верхний раздел changelog — текст для GitHub Releases. Используй абсолютные ссылки на файлы нужного тега, чтобы они открывались и вне репозитория.
2. В [dots/hyprland/VERSION](../dots/hyprland/VERSION) запиши `3.1.0` без префикса. Это версия для установки из исходного ZIP без `.git`. В Git учитывается также ближайший числовой тег, если он новее. **Settings → About** сравнивает версии численно: `v3.1.0` новее `v3.0`.
3. Пересобери изменённые компоненты и проверь их `dist/` по [инструкции разработчика](DEVELOPMENT.md). В ZIP темы Zen входит её README. Не пересобирай подписанные APK ради правки документации. Проверь в отдельном профиле IDE установку ZIP, открытие обоих графов и получение событий сборки.
4. Выполни проверки из корня репозитория. Команды ниже не создают тег и не меняют рабочий стол:

```sh
python3 scripts/check.py
python3 installers/let/tests/test_installer.py
python3 dots/hyprland/tests/test_dots_update.py
python3 apps/android/letwidgets/tests/release_test.py
for sums in apps/jetbrains/*/dist/SHA256SUMS apps/android/letwidgets/dist/SHA256SUMS apps/wear-os/watchfaces/dist/SHA256SUMS; do
  base=$(dirname "$sums")
  # У Gradle-сборок имена файлов уже содержат префикс dist/.
  if grep -q '  dist/' "$sums"; then base=$(dirname "$base"); fi
  manifest="$PWD/$sums"
  (cd "$base" && sha256sum -c "$manifest") || exit 1
done
git diff --check
git status --short
```

5. Зафиксируй только относящиеся к выпуску файлы. Убедись, что нужный коммит отправлен в GitHub, проверки прошли, а тег ещё не существует. Не включай личные профили, локальные ключи и кэши Gradle.

## Что произойдёт при отправке тега

**Любой push тега запускает [LetWidgets release](../.github/workflows/devwidgets-release.yml).** Для проверки не отправляй тестовые теги. Сначала проверь [настройку ключа Android](../apps/android/letwidgets/README.md#automatic-github-releases). Не публикуй пустой релиз заранее: workflow не заменяет уже опубликованный выпуск.

- Для `v3.1.0` workflow установит имя версии APK `3.1.0`, а код версии — `1000 + GITHUB_RUN_NUMBER`. В репозитории останется LetWidgets 5.0. У этой сборки новый сертификат: проверь, что секреты для подписания соответствуют именно ему. До публикации проверь совместимость кода версии и подписи с предыдущим APK.
- Workflow создаёт черновик с автоматически сгенерированным описанием и списком коммитов, загружает APK, исходники **Android-приложения** и `SHA256SUMS`, затем публикует выпуск. Архив **всего репозитория** — отдельный GitHub Source code (zip); именно в нём находятся дотсы и каталоги `dist/` с плагинами и темами.
- Если загрузка прервётся, проверь черновик и журнал Actions. Повторный запуск может продолжить работу с черновиком. Не меняй ключ подписи ради повторной попытки.

## После публикации

1. Workflow не копирует `changelog.md` в описание. Для v3.1.0 получи готовый раздел и вставь его в **Releases → Edit**, сохранив нужные автоматические примечания:

   ```sh
   sed -n '/^# Let v3\.1\.0 /,/^\*\*Full changelog:\*\*/p' changelog.md
   ```

2. Проверь [публичный выпуск](https://github.com/ra1zzzengpt/Homelet/releases/latest), ссылки на ZIP и контрольные суммы. Убедись, что это стабильный релиз, а не черновик или prerelease.
3. На тестовой установке v3.0 открой **Super+I → About → Check for updates**. После обновления проверь версию, порядок модулей, уведомления и путь к резервной копии. Плагины IDE и тема Zen [обновляются отдельно](INSTALL.md#обновление-с-v30).
