# RustTypos RU — лендинг и релизы

Это отдельный репозиторий только для **страницы загрузки** расширения RustTypos RU и готовых релизов. Исходный код расширения здесь не публикуется: в репозитории лежат `index.html`, стили, скриншоты, скрипт релиза и `version.json`. Скачиваемый ZIP собирается скриптом из рабочей папки расширения и загружается в **GitHub Releases**.

- Сайт (GitHub Pages): `https://Roager22.github.io/rusttypos-ru/`
- Последний релиз: `https://github.com/Roager22/rusttypos-ru/releases/latest`
- Кнопка «Скачать» ведёт на постоянную ссылку:
  `https://github.com/Roager22/rusttypos-ru/releases/latest/download/rusttypos-ru.zip`
  Поэтому она **всегда отдаёт последний опубликованный релиз**.

Если репозиторий или ник на GitHub другие — поменяйте `owner` и `repo` в [`site-config.js`](site-config.js); скрипт релиза читает их оттуда.

## Что в репозитории

```
rusttypos-ru-site/
├── index.html          лендинг: возможности, скриншоты, инструкции, FAQ
├── styles.css          стили (адаптив + мобильная версия)
├── script.js           кнопка «Скачать», версия из version.json, вкладки ОС, копирование команд, лайтбокс
├── site-config.js      owner / repo / имя ассета / версия (обновляется скриптом релиза)
├── version.json        актуальная версия и дата (обновляется скриптом релиза)
├── assets/             скриншоты, иконки, og-image.png
├── scripts/release.py  сборка ZIP + загрузка GitHub Release + обновление версии + git commit/push
├── scripts/release.sh  обёртка для release.py
├── .nojekyll           чтобы GitHub Pages не обрабатывал сайт через Jekyll
└── .gitignore          dist/ (собранные ZIP) не коммитится
```

## Первая публикация (один раз)

1. Создайте на GitHub **публичный** репозиторий `rusttypos-ru` в аккаунте `Roager22` (или свой и поправьте `site-config.js`).
2. Отправьте туда этот репозиторий:
   ```bash
   cd rusttypos-ru-site
   git remote add origin https://github.com/Roager22/rusttypos-ru.git
   git push -u origin main
   ```
3. Включите GitHub Pages: **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `main`, папка `/ (root)` → Save**.
   Через минуту-другую сайт будет доступен по адресу `https://roager22.github.io/rusttypos-ru/`.
4. Создайте токен для загрузки релизов (нужен только для скрипта):
   - **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**;
   - доступ только к репозиторию `rusttypos-ru`, право **Contents: Read and write**;
   - сохраните токен и выполните в терминале:
     ```bash
     export GITHUB_TOKEN=github_pat_...
     ```
   Вместо токена можно установить [GitHub CLI](https://cli.github.com/), выполнить `gh auth login` — скрипт сам возьмёт токен через `gh auth token`.
5. Опубликуйте первую версию (см. ниже) — кнопка «Скачать» заработает после появления первого релиза.

## Как выпустить обновление расширения

1. Поднимите версию в `manifest.json` расширения (`../rust-typo-extension/manifest.json`), например `0.1.1` → `0.1.2`.
2. Убедитесь, что локальный репозиторий сайта на ветке `main` и есть доступ на push (SSH-ключ или credential helper).
3. Запустите:
   ```bash
   cd rusttypos-ru-site
   export GITHUB_TOKEN=...        # если ещё не в окружении
   ./scripts/release.sh
   ```

Скрипт сделает всё сам:

- соберёт `dist/rusttypos-ru.zip` и `dist/rusttypos-ru-<версия>.zip` **только из файлов готового расширения** (`manifest.json`, JS/HTML/CSS, `engine/`, `data/`, `icons/`, лицензии и инструкции). Папки `engine-src/` (исходники Rust) и `test/` в архив не попадают;
- создаст релиз `v<версия>` (или обновит существующий с тем же тегом), загрузит в него `rusttypos-ru.zip` и `rusttypos-ru-<версия>.zip`, заменив старые файлы с такими же именами, и сделает релиз последним (`make_latest`);
- проверит, что ссылка `releases/latest/download/rusttypos-ru.zip` уже отдаёт файл нужного размера;
- обновит `version.json`, `site-config.js` и версию/дату в `index.html`;
- сделает коммит `Release v<версия>` и `git push` — GitHub Pages обновится автоматически (обычно 1–2 минуты).

После этого кнопка «Скачать» на сайте отдаёт уже новый ZIP, а на странице обновится номер версии.

### Полезные флаги

```bash
./scripts/release.sh --dry-run      # собрать ZIP и обновить файлы, не трогая GitHub и git
./scripts/release.sh --no-push      # загрузить релиз и закоммитить, но не пушить
./scripts/release.sh --skip-release # только собрать ZIP и обновить файлы сайта
./scripts/release.sh --notes "Что нового: ..."   # добавить строки в описание релиза
```

Если версию не поднимать, скрипт перезальёт файлы в существующий релиз `v<версия>` (старые ассеты заменяются). Но для пользователей лучше всегда увеличивать версию.

## Ручная публикация (без скрипта и токена)

1. Соберите архив: `python3 scripts/release.py --dry-run` — появится `dist/rusttypos-ru.zip` (и версионная копия).
2. На GitHub: **Releases → Draft a new release** → тег `v<версия>` → прикрепите `dist/rusttypos-ru.zip` **с именем ровно `rusttypos-ru.zip`** (и при желании `rusttypos-ru-<версия>.zip`) → **Publish release**. Убедитесь, что релиз отмечен как **Latest**.
3. Обновите `version.json` и `site-config.js` (версия/дата), сделайте коммит и push в `main`.

## Локальный просмотр

```bash
cd rusttypos-ru-site
python3 -m http.server 8765 --bind 127.0.0.1
# открыть http://127.0.0.1:8765/
```

Кнопка «Скачать» на локальной странице ведёт на GitHub Releases (нужен опубликованный релиз). Скриншоты в `assets/` сделаны с текущей версии расширения; при желании их можно переснять и заменить файлы с теми же именами.

## Безопасность и приватность

- В репозитории нет исходного кода расширения и токенов.
- `dist/` с собранными ZIP в git не коммитится (см. `.gitignore`).
- Токен `GITHUB_TOKEN` нужен только скрипту релиза и не сохраняется в файлы.
