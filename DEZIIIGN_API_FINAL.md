# DEZIIIGN / HSE Books · полная спецификация API для агентов

Рабочая реконструкция по состоянию на 1 декабря 2026 года. В документе собраны 91 известная HTTP-операция и 52 схемы данных OpenAPI, контракт локального MCP `hsedesign` и примеры для книг, глав, лонгридов, изображений и экспорта. Публичный контракт поставщика не найден. Для каждого маршрута указан уровень подтверждения.

- [Рабочий порядок и MCP](#0-mcp-hsedesign-и-рабочий-порядок)
- [Уровни проверки и базовые адреса](#1-как-читать-спецификацию)
- [Чтение и каталог](#2-чтение-и-каталог)
- [Запись](#3-запись)
- [Медиа и обложки](#4-медиа-и-обложки)
- [PDF и проверка результата](#5-pdf-и-проверка-результата)
- [Ошибки и совместимость](#6-ошибки-и-совместимость)
- [Индекс основных операций](#7-индекс-основных-операций)
- [Остальные 56 маршрутов](#8-спецификации-ещё-56-маршрутов)
- [Источники и проверка](#9-источники-и-проверка)
- [Полный OpenAPI 3.1](#10-полный-openapi-31)

## 0. MCP hsedesign и рабочий порядок

Предпочитай MCP `hsedesign` для поддерживаемых им правок. Контракт ниже относится к локальному серверу, для прямых вызовов используй HTTP-спецификацию в этом же документе.

1. Определи, к чему относится задача — ко всей книге или к одной главе. Найди ID нужного объекта и прочитай текущее состояние.
2. Перед записью проверь, что проект принадлежит авторизованной учётной записи и открыт как черновик со статусом `0`.
3. При правке по API меняй только запрошенные поля. Сохраняй исходные блоки, вложения, ссылки и метаданные.
4. После записи заново прочитай объект. Для перестановки сверь порядок ID, для текста — сохранённое значение, для медиа — готовность файла и отрисовку в превью.
5. Если запрос завершился с ошибкой или без ответа, перечитай черновик перед повтором. Серия запросов может выполниться частично.

### Доступ и адреса редактора

- Для `project` используй 32-символьный шестнадцатеричный ID проекта или главы. MCP также принимает ссылки `project`, `edit` и `preview` для поддерживаемых доменов DEZIIIGN и HSE Design.
- Превью книги доступно по шаблону `https://deziiign.com/books/book-preview/<bookId>`, превью главы — `https://deziiign.com/book-preview/<projectId>`, редактор книги — `https://deziiign.com/books/book-edit/<bookId>`. Для MCP передавай `projectId` главы.
- Для авторизованного доступа локальный клиент использует `HSEDESIGN_TOKEN` или учётные данные из `hsedesign-auth`. Для новых загрузок укажи на стороне сервера `HSEDESIGN_MEDIA_ROOT`. Храни токен вне логов и примеров.

### Вход через сайт с версии 0.2.0

Команда `python3 setup-mcp.py --browser` подключает `hsedesign-browser` для управления редактором в отдельном профиле и `hsedesign` для поиска, публичного чтения и визуального гайда. Введите логин и пароль на странице ВШЭ в открывшемся браузере. Вход действует в этом профиле. Описанные ниже операции прямого HTTP API и их авторизация относятся к отдельному режиму. [Установка и команды](README.md)

### Инструменты MCP

| Инструмент | Результат и ограничения |
|---|---|
| `visual_guide()` | Текст руководства. Также доступен как `hsedesign://guide/visual` |
| `visual_example(example)` | JPEG образца. Варианты `care-opener`, `care-cover`, `signals-diagram` |
| `search_projects(query, page=1, limit=10)` | Публичные карточки по тексту запроса |
| `search_tags(query, limit=10)` | Каталожные теги и их `tag_id` |
| `projects_by_tag(tag_id, page=1, limit=10)` | Публичные проекты по тегу |
| `list_my_projects(status=0, page=1, limit=10)` | Проекты текущего аккаунта. Допустимы `status=0` для черновиков и `status=1` для публикаций |
| `inspect_project(project, offset=0, limit=20)` | Карточка, `cover_revision`, `total_blocks`, `blocks`, `next_offset`. Для `offset` минимум 0, для `limit` диапазон 1–100 |
| `create_draft(title)` | Создаёт отдельный проект-черновик и возвращает карточку. Строка `title` обязательна |
| `upload_image(project, path)` | Загружает файл для своего черновика и возвращает объект `Media`. Путь относительно `HSEDESIGN_MEDIA_ROOT` |
| `compose_chapter(project, blocks, apply=false, revision=null)` | Строит план с ревизией или сохраняет ранее согласованный план. `blocks` — массив объектов `Block` |
| `set_cover(project, media, cover_revision)` | Назначает медиа обложкой по свежей ревизии. Возвращает карточку и признаки `verified`, `container_changed` |

`Block` содержит обязательные `key` и `style`. Варианты `style` перечислены ниже. Поля `text`, `caption`, `background`, `anchor` — необязательные строки. `media` — необязательный объект `Media`, применимый к `normal` и `image`. `Media` содержит `file_id` из 32 шестнадцатеричных символов, `mime` со значением `image/jpeg`, `image/png` или `image/gif` и `verified_complete: true`. Оба объекта отклоняют дополнительные поля.

### Пример правки через MCP

1. Используй `list_my_projects(status=0)` для поиска своих черновиков, `inspect_project(project, offset, limit)` — для чтения карточки и блоков. Продолжай по `next_offset`, пока он задан. Для отдельного нового черновика есть `create_draft(title)`.
2. Вызови `upload_image(project, path)` для нового медиа. Путь задаётся относительно `HSEDESIGN_MEDIA_ROOT`. Результат с полями `file_id`, `mime`, `verified_complete` передавай в `media` без переименования полей.
3. Вызови `compose_chapter(project, blocks, apply=false)`. Проверь операции в плане, затем повтори вызов с теми же `blocks`, `apply=true` и возвращённой `revision`.
4. Для обложки используй `set_cover(project, media, cover_revision)`. Бери `cover_revision` из свежей карточки главы.

Пример запроса плана на правку одного существующего блока. Подставь `key` и `style` из `inspect_project`.

```json
{
  "project": "<projectId главы>",
  "apply": false,
  "blocks": [
    {
      "key": "<key блока из inspect_project>",
      "style": "normal",
      "text": "Новая редакция абзаца.<br><br><a href=\"https://example.org/\">Источник</a>"
    }
  ]
}
```

- `normal` — текст или текст с изображением. `medium` — подзаголовок. `colored` — цветная плашка. `image` — отдельное изображение, которому нужно вложение.
- Для нового блока задай стабильный `key`. Для существующего возьми ключ из карточки. При точечной правке передавай только изменяемые поля, текущий `style` и `key`.
- Порядок в `compose_chapter` задаёт последовательность указанных блоков в занимаемых ими местах. Новые блоки получают места в конце. Для вставки рядом с конкретным существующим абзацем после создания может понадобиться отдельное перемещение.
- `pending_media` означает, что файл ещё обрабатывается. В `unverified_media` сайт вернул медиа, но клиент не смог сопоставить его с исходной загрузкой по ID. В таком случае сравни готовое изображение с исходником и проверь превью.

## 1. Как читать спецификацию

| Уровень | Что означает |
|---|---|
| `verified` | Запрос или ответ проверен на собственном черновике либо публичном проекте |
| `client` | Контракт зафиксирован в локальном клиенте. Отдельной проверки в этой сессии не было |
| `frontend` | Вызов найден в редакторе. Серверный ответ, обязательность отдельных полей или побочный эффект могли не проверяться |
| `draft-rejected` | На черновике подтверждён отказ. Формат успешного ответа отдельно не проверялся |

В OpenAPI уровень хранится в `x-evidence`. Операции записи имеют `x-mutates-state: true`, в том числе `GET .../UpdateStatus`. Открытые схемы позволяют сохранять дополнительные поля ответа при обновлении. Отсутствие поля в схеме означает, что оно не описано, а пустая схема ответа означает, что его структура не установлена.

| Назначение | Базовый URL |
|---|---|
| Книги и карточки проектов | `https://api.mediiia.ru/geograffee/api/` |
| Блоки и настройки лонгридов | `https://api.mediiia.ru/longreads/api/` |
| Каталог тегов | `https://api.mediiia.ru/tags/api/` |
| Данные текущего пользователя | `https://auth.mediiia.ru/connect/userinfo` |
| Загрузка TUS | `https://uploader.mediiia.ru/upload/` |
| Готовые медиа | `https://files.mediiia.ru/` |

Для закрытых проектов используй пользовательский bearer-токен из защищённого окружения. `GET /connect/userinfo` возвращает `account_id`, который локальный клиент сопоставляет с автором или создателем. Локальная настройка использует `HSEDESIGN_TOKEN` или `hsedesign-auth`. Статус `0` подтверждён для черновика, `1` — для опубликованной карточки. В редакторе также обнаружено значение `10` для доступа по ссылке. Полный перечень статусов и разрешённых переходов не установлен.

Идентификаторы передавай как строки. `bookId` связывает главы, `projectId` относится к карточке конкретной главы, `longreadId` относится к её содержимому, `postId` относится к блоку. `authorId` передаётся как `idUser` при чтении лонгрида. У тегов встречаются непрозрачные ID, которые выходят за пределы шаблона hex UUID. Не преобразовывай их к UUID без проверки.

## 2. Чтение и каталог

### Публичный проект и лонгрид

```http
GET /geograffee/api/project/Get?idProject=<projectId>
GET /longreads/api/post/GetMany?idUser=<authorId>&idLongread=<longreadId>
```

Первый запрос возвращает карточку с `projectId`, `authorId`, `longreadId`, `status`, локализованным `title`, `titleImages` и полями книги. Второй возвращает массив блоков. Редактор в запросе счётчика опускает `idUser`, а локальный клиент передаёт его для полного чтения. Сортируй по `position`. При анонимном запросе доступ зависит от видимости проекта.

### Книга и её оглавление

```http
GET /geograffee/api/book/Get?id=<bookId>
GET /geograffee/api/project/GetList?bookId=<bookId>&projectFilter=8&isLite=false&isContextIgnored=true
```

В ответе `GetList` бери проекты из `data`. В карточках глав сверяй `bookId` и `bookChapterNumber`. В метаданных головного проекта `bookChapterNumber` может быть `null`. Превью книги открывается по `https://deziiign.com/books/book-preview/<bookId>`, глава — по `https://deziiign.com/book-preview/<projectId>`.

### Списки проектов и теги

| Режим | Параметры, которые использует клиент |
|---|---|
| Поиск опубликованных по названию | `AutoCompletePaging` с `key`, `projectStatus=1`, `page`, `limit` |
| Свои проекты | `GetList` с `authorIds=<account_id>`, `projectStatus`, `projectFilter=1`, `isContextIgnored=true`, `onlyAuthors=false`, `page`, `limit` |
| Опубликованные по тегу | Те же параметры каталога с `tagIds=<tagId>` вместо `authorIds` и `projectStatus=1` |
| Дерево тегов | `/tags/api/tags/GetTagsTree?search=<строка>&lang=ru&status=0&isHeaderIgnored=true`. Вложенные узлы лежат в `additionalTags` |

В каталогах локальный клиент принимает `page` от 1 и `limit` от 1 до 35. Это ограничение клиента. Поля наблюдаемой пагинации — `page`, `pages`, `count`, `limit`, `offset` внутри `paging`.

### Чтение через локальный Python-клиент

```python
import os

from hsedesign_mcp.site import Site

site = Site(os.environ["HSEDESIGN_TOKEN"])
chapter = site.project(os.environ["DEZIIIGN_CHAPTER_ID"])
for block in site.blocks(chapter):
    print(block["position"], block["postId"], block["style"])
```

## 3. Запись

### Проекты и книги

- Отдельный проект создаётся через `POST /geograffee/api/project/Add`. Шаблон локального клиента использует `authorId`, `title` в виде массива `{lang, name}`, `status=0`, `seasonId=""`, `competitionId=null` и `tagsID=[]`. ID возвращается как JSON-строка или текст.
- В редакторе создание книги идёт через `POST /geograffee/api/book/Add` с `title`, `status=0` и `bookType`. Числовые значения типов книг не сверены. Для обновления редактор пересылает полный объект, меняя `title`, `coAuthorIds`, `tagIds`, `bibliographyLink`, `publisher`, `isProtected`.
- `AddBookInfo`, `UpdateBookInfo`, `RemoveBookInfo` получают `{projectId, bookId, bookChapterNumber}`. Для добавления и отсоединения редактор передаёт `0`, для перестановки — целевой номер начиная с 1. На черновике проверено отсоединение. Глава осталась доступна отдельным проектом со всеми блоками.
- Публикация изменяет видимость. Интерфейс может менять статусы книги и её глав отдельными вызовами. Для такого действия сверяй состояние всей книги и разрешение пользователя.

### Блоки

| Поля блока | Практическое назначение |
|---|---|
| `postId`, `longreadId`, `userId`, `position` | Идентификация и порядок |
| `style`, `text`, `title`, `caption`, `color`, `localization`, `anchorText` | Текст, представление и подписи |
| `attachments`, `additionalInfo` | Файлы и настройки блока |
| `dateCreate`, `dateLastChange`, `page`, `positionOnPage` | Поля ответа, которые стоит сохранить при обновлении |

Обычный блок добавляй через `Add` с `postId="string"`. Локальный шаблон добавляет `projectId` и стабильный `viBlockKey` в `additionalInfo`. Сайт возвращает назначенный ID. Для изменения прочитай текущий объект, сохрани остальные поля и отправь полный объект через `Update`. В тексте книги проверены `<br>`, `<b>`, `<i>` и `<a href="…">`. При точечной правке существующего `bibliography` или `image_sources` сохраняй его стиль и существующие ссылки.

```json
{
  "postId": "<готовый postId>",
  "newPosition": -3
}
```

Это тело `POST /longreads/api/post/IncrementPosition`. Вычисли смещение как разность фактических `position` в новой и старой точке. После движения перечитай главу и сравни порядок. Для `UpdatePosition` и `MovePost` смотри схемы OpenAPI в разделе 10. Успешные серверные ответы для этих маршрутов ещё не проверены.

При таймауте `Add` ищи `viBlockKey` в свежем списке. Повтор удаления начинай со сверки, остался ли нужный `postId`. Перед удалением раздела сохраняй его JSON и файлы, чтобы восстановить содержимое. Атомарной операции «сравнить и сохранить» в проверенном потоке нет. Пакет правок проверяй после каждого этапа.

## 4. Медиа и обложки

1. Создай TUS-сессию и сохрани `Location`. В `Upload-Metadata` локальный клиент передаёт пары `ключ base64(значение)` через запятую. Имена полей — `type`, `contentType`, `name`, `filetype`, `filename`.
2. В `HEAD` сверяй `Upload-Length` и `Upload-Offset`. В `PATCH` передавай байты с текущим смещением и типом `application/offset+octet-stream`. Контрольный `HEAD` должен вернуть смещение, совпадающее с полной длиной.
3. ID из `Location` используется в `attachments[].file.fileId`. Локальный клиент хранит сессии по SHA-256, отправляет куски по 4 МиБ и принимает JPEG, PNG и GIF до 64 МиБ. Это пределы клиента. Общие ограничения редактора описаны отдельно. [Гайд DEZIIIGN](https://pro.deziiign.com/project/gajd-po-platforme-kak-sozdat-akkaunt-i-za-fd751ceb092c4f99b6752e8d08216197) · [Протокол TUS](https://tus.io/protocols/resumable-upload)
4. После записи найди в `attachments[].files` вариант `size="original"` с URL и признаками `inProgress=false` и `isDeleted=false`. Готовый вариант может получить новый ID, а `originalFileId` часто приходит `null`. Если происхождение нельзя сверить по метаданным, сравни готовое изображение с исходником.

Шаблон прикрепления к новому блоку из локального клиента:

```json
{
  "postAttachmentId": "",
  "referenceId": "",
  "type": 0,
  "text": "Подпись",
  "description": "Подпись",
  "isDeleted": false,
  "file": {
    "fileId": "<ID из TUS>",
    "containerId": "string",
    "isNew": true,
    "type": "image/jpeg",
    "url": "string",
    "size": "string",
    "localization": "Ru"
  }
}
```

Для отдельного изображения согласуй `caption`, текст и описание вложения и `captionPosition.bottom`. `captionPosition` в `additionalInfo` хранится как JSON-строка. Для блока «текст + изображение» локальная сборка прячет отдельную подпись и при необходимости хранит атрибуцию рядом с основным текстом.

Обложку назначает `POST /geograffee/api/UploadFiles/Upload` с `{fileId, profileId, service:"geography", entityType:"projectimage"}`. `profileId` здесь — ID проекта главы. Сверяй `titleImages` и превью. Для проверенной книги размер обложек — 1140 × 1600 px.

## 5. PDF и проверка результата

```http
POST /geograffee/api/Project/PrintPdf
```

```json
{
  "projectId": "<projectId главы>",
  "orientation": true,
  "size": "A4",
  "localization": "Ru",
  "isPresentation": false,
  "isOutsideTextPosition": false
}
```

Авторизованный вызов на черновике вернул `400` и `Project must be published`. Формат успешного результата не проверялся. По инструкции Школы дизайна штатный PDF запрашивают для каждой главы через меню «Поделиться», проверяют уведомления и объединяют главы в один файл. [Инструкция Школы дизайна по выгрузке PDF](https://docs.360.yandex.ru/view/d/9WRnVIWHeRN8hZ_KXKUgNiPegnqahzm72s0qoIz-cKg6ME1HdlhGdTl3Zw)

Если нужен файл с черновика, вычитай актуальные главы, загрузи оригиналы с CDN и собери печатный PDF с выделяемым текстом, подписями и ссылками. Проверь текст и порядок через `pdftotext`, изображения через `pdfimages -list`, внешние и внутренние переходы через `pdfinfo -url` и `pdfinfo -dests`. Сверяй набор URL, потому что ссылка, перенесённая на две строки, может дать несколько аннотаций.

## 6. Ошибки и совместимость

| Сигнал | Как трактовать |
|---|---|
| `401`, `403` | Проверь авторизацию, доступ к проекту и тип операции. В отдельном HTTP-клиенте встречался HTML-отказ, а в авторизованном запросе браузера — содержательная ошибка сервера |
| `400 Project must be published` | Подтверждённое ограничение штатной печати для черновика |
| `404`, `410` для TUS | Сессия недоступна или истекла. Создай новую после проверки локального состояния |
| `409` у TUS | Конфликт смещения по протоколу. Перечитай `HEAD` перед повтором |
| Успех записи, но медиа обрабатывается | Перечитай обработанные варианты, затем проверь картинку в превью |
| Ревизия плана изменилась | Перечитай проект и подготовь новый план перед записью |
| Ответ на мутацию потерян | Сначала выясни, сохранилось ли изменение. Для нового блока используй стабильный ключ, для перестановки — фактический порядок |

В API наблюдались текстовые, HTML и пустые ответы об ошибках. Единого подтверждённого JSON-контракта для ошибок, лимитов частоты запросов или ключей идемпотентности нет.


## 7. Индекс основных операций

| Метод и путь | Назначение | Уровень |
|---|---|---|
| `GET /connect/userinfo` | Прочитать идентификатор текущего аккаунта | `verified` |
| `GET /geograffee/api/project/Get` | Прочитать карточку проекта или главы | `verified` |
| `GET /geograffee/api/project/GetList` | Получить страницу проектов или глав книги | `verified` |
| `GET /geograffee/api/project/AutoCompletePaging` | Искать по названию опубликованного проекта | `verified` |
| `POST /geograffee/api/project/Add` | Создать отдельный проект-черновик | `client` |
| `POST /geograffee/api/project/Update` | Обновить карточку проекта | `frontend` |
| `GET /geograffee/api/project/UpdateStatus` | Изменить статус проекта | `frontend` |
| `POST /geograffee/api/Project/UpdateTagsForProject` | Изменить набор тегов проекта | `frontend` |
| `GET /geograffee/api/book/Get` | Прочитать метаданные книги | `verified` |
| `GET /geograffee/api/book/GetList` | Запросить список книг | `frontend` |
| `GET /geograffee/api/book/GetBookTags` | Запросить теги книг | `frontend` |
| `POST /geograffee/api/book/Add` | Создать книгу | `frontend` |
| `POST /geograffee/api/book/Update` | Обновить метаданные книги | `frontend` |
| `POST /geograffee/api/book/UpdateStatus` | Изменить статус книги | `frontend` |
| `POST /geograffee/api/Book/UpdatePublishAvailability` | Изменить доступность книги | `frontend` |
| `POST /geograffee/api/project/AddBookInfo` | Присоединить проект как главу | `frontend` |
| `POST /geograffee/api/project/UpdateBookInfo` | Переставить главу | `frontend` |
| `POST /geograffee/api/project/RemoveBookInfo` | Отсоединить главу | `verified` |
| `GET /longreads/api/post/GetMany` | Прочитать блоки лонгрида | `verified` |
| `GET /longreads/api/post/Get` | Прочитать один блок | `frontend` |
| `POST /longreads/api/post/Add` | Добавить блок в лонгрид | `verified` |
| `POST /longreads/api/post/Update` | Обновить полный объект блока | `verified` |
| `POST /longreads/api/post/Delete` | Удалить блок | `verified` |
| `POST /longreads/api/post/IncrementPosition` | Сдвинуть блок относительно текущего места | `verified` |
| `POST /longreads/api/post/UpdatePosition` | Установить позицию блока альтернативным методом | `frontend` |
| `POST /longreads/api/post/MovePost` | Перенести блок между лонгридами | `frontend` |
| `POST /longreads/api/Longread/Update` | Обновить настройки лонгрида | `frontend` |
| `GET /tags/api/tags/GetTagsTree` | Получить дерево тегов | `verified` |
| `GET /tags/api/tags/GetTag` | Запросить карточку тега | `frontend` |
| `POST /geograffee/api/UploadFiles/Upload` | Назначить загруженный файл обложкой | `verified` |
| `POST /geograffee/api/Project/PrintPdf` | Запросить штатный PDF главы | `draft-rejected` |
| `POST /upload/` | Создать TUS-сессию загрузки | `verified` |
| `HEAD /upload/{uploadId}` | Сверить смещение и полный размер файла | `verified` |
| `PATCH /upload/{uploadId}` | Добавить байты к TUS-загрузке | `verified` |
| `GET /{mediaPath}` | Скачать готовый файл с CDN | `verified` |

## 8. Спецификации ещё 56 маршрутов

У каждой операции указаны видимые в редакторе поля и результат публичной проверки, если она проводилась. Поля JSON описывают форму вызова редактора. Обязательность на сервере и полнота схем у этих операций не подтверждены. Массивы в query передаются повторением ключа, например `tagIds=<tagId>&tagIds=<secondTagId>`. Для записи задан пользовательский bearer. Права по ролям не проверялись.

В OpenAPI `x-source` указывает файл клиента, `x-request-coverage` и `x-response-coverage` описывают границы схемы, а `x-live-check` хранит HTTP-статус, тип содержимого и имена параметров анонимной проверки. Код отказа относится к проверенному набору параметров. Сам по себе он ничего не говорит о существовании ресурса и правах других ролей.

### 1. Автодополнение по названиям проектов

`GET /geograffee/api/project/AutoComplete` · `verified`

- Query содержит `key` (string), `competitionIds` (массив OpaqueId), `limit` (integer).
- Ответ `200`. Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки. Схема `массив ProjectSummary`.
- Анонимная проверка (`key`, `limit`) дала HTTP 200, `application/json`.
- Интерфейс конкурса передаёт key и competitionIds. Общий поиск проверен с key и limit.

### 2. Автодополнение по главам

`GET /geograffee/api/project/AutoCompleteChapters` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (без query) дала HTTP 404, `text/plain`.

### 3. Коллекция проектов автора

`GET /geograffee/api/project/GetCollectionByAuthorId` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (`idAuthor`) дала HTTP 404, `text/plain`.

### 4. Коллекция проектов конкурса

`GET /geograffee/api/project/GetCollectionByCompetitionId` · `frontend`

- Query содержит `idCompetition` (OpaqueId), `projectStatus` (integer), `projectFilter` (integer).
- Ответ `2XX`. Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки. Схема `массив ProjectSummary`.
- Анонимная проверка (без query) дала HTTP 404, `text/plain`.

### 5. Коллекция проектов сезона

`GET /geograffee/api/project/GetCollectionBySeasonId` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (без query) дала HTTP 404, `text/plain`.

### 6. Коллекция проектов по тегу

`GET /geograffee/api/project/GetCollectionByTagId` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (`idTag`) дала HTTP 404, `text/plain`.

### 7. Коллекция проектов команды

`GET /geograffee/api/project/GetCollectionByTeamId` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (без query) дала HTTP 404, `text/plain`.

### 8. Выборка карточек по списку ID

`GET /geograffee/api/project/GetListForAuthorIdsAndProjectIds` · `verified`

- В части вызовов клиента встречается написание `/geograffee/api/Project/GetListForAuthorIdsAndProjectIds`.
- Query содержит `projectIds` (массив OpaqueId), `appNameIgnore` (boolean), `isContextIgnored` (boolean), `isLite` (boolean), `onlyAuthors` (boolean).
- Ответ `200`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Анонимная проверка (`projectIds`, `appNameIgnore`, `isContextIgnored`, `isLite`, `onlyAuthors`) дала HTTP 200, `application/json`.
- Проверена выборка по projectIds. Режим выборки по авторам упоминается в имени метода. Имена параметров этого режима не установлены.

### 9. Сокращённая выдача проектов для окна выбора

`GET /geograffee/api/project/GetListLiteModal` · `verified`

- Query содержит `limit` (integer).
- Ответ `200`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Анонимная проверка (`limit`) дала HTTP 200, `application/json`.

### 10. Выдача проектов для витрины

`GET /geograffee/api/project/GetMainPage` · `verified`

- Query содержит `offset` (integer), `limit` (integer), `sort` (string / integer), `tagIds` (массив OpaqueId), `hasProductCards` (boolean), `onlyBooks` (boolean), `isLite` (boolean), `projectStatus` (массив integer).
- Ответ `200`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Анонимная проверка (`limit`, `offset`, `projectStatus`, `isLite`) дала HTTP 200, `application/json`.

### 11. Другие проекты с тем же тегом

`GET /geograffee/api/project/GetOtherProjectsForTag` · `verified`

- Query содержит `tagIds` (массив OpaqueId), `excludeProjectIds` (массив OpaqueId), `globalTypes` (массив string), `projectStatus` (массив integer), `isLite` (boolean), `limit` (integer), `contexts` (массив string), `isContextIgnored` (boolean), `requiredTagIds` (массив OpaqueId).
- Ответ `200`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Анонимная проверка (`tagIds`, `excludeProjectIds`, `projectStatus`, `isLite`, `limit`) дала HTTP 200, `application/json`.

### 12. Конкурсы или практики с участием пользователя

`GET /geograffee/api/project/GetParticipateCompetitions` · `frontend`

- Query содержит `isPractice` (boolean).
- Ответ `2XX`. Редактор читает totalProjectsCount. Остальные поля не установлены. Схема `object`.
- Анонимная проверка (`isPractice`) дала HTTP 403, `application/problem+json`.

### 13. Проекты конкретного конкурса

`GET /geograffee/api/project/GetProjectsByCompetition` · `frontend`

- Query содержит `competitionId` (OpaqueId).
- Ответ `2XX`. Клиент берёт первый элемент массива. Схема элемента не установлена. Схема `массив произвольное JSON-значение`.
- Анонимная проверка (без query) дала HTTP 403, `application/problem+json`.

### 14. Фильтр проектов

`GET /geograffee/api/project/GetProjectsByFilter` · `frontend`

- В части вызовов клиента встречается написание `/geograffee/api/Project/GetProjectsByFilter`.
- Параметры запроса не установлены.
- Ответ `2XX`. Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки. Схема `массив ProjectSummary`.
- Анонимная проверка (`tagIds`, `projectStatus`, `limit`) дала HTTP 500, `text/plain`.
- На странице исследования клиент сериализует объект фильтра в query. Поля конкретной формы не установлены.

### 15. Теги проектов

`GET /geograffee/api/project/GetProjectTags` · `frontend`

- Query содержит `tagIds` (массив OpaqueId), `projectStatus` (массив integer), `limit` (integer).
- Ответ `200`. Клиент читает JSON. Структура значения не установлена.
- Анонимная проверка (`tagIds`, `projectStatus`, `limit`) дала HTTP 200, `application/json`.
- Обёртка редактора передаёт объект фильтра. Запрос с набором полей из x-live-check вернул 200. Форма результата и применение фильтров не подтверждены.

### 16. Похожие проекты

`GET /geograffee/api/project/GetSimilar` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (`idProject`) дала HTTP 404, `text/plain`.

### 17. Похожие проекты по координатам

`GET /geograffee/api/project/GetSimilarByCoordinate` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (без query) дала HTTP 404, `text/plain`.

### 18. Лента проектов по подпискам

`GET /geograffee/api/project/GetSubscriptionProjects` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Клиент читает JSON. Структура значения не установлена.
- Анонимная проверка (`limit`) дала HTTP 400, `application/problem+json`.
- Клиент сериализует объект фильтра в query. Состав объекта не установлен.

### 19. Проекты по тегам

`GET /geograffee/api/project/GetTagsProjects` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (`tagIds`, `limit`) дала HTTP 404, `text/plain`.

### 20. Применить обрезку обложки проекта

`POST /geograffee/api/project/Crop` · `frontend`

- JSON `ProjectCropRequest` содержит `projectId` (OpaqueId), `crop` (object), `crop.x` (number), `crop.y` (number), `crop.width` (number), `crop.height` (number), `crop.heigth` (number), `crop.library` (string).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Клиент отправляет и height, и heigth с одинаковым значением. Система координат и форматы для других библиотек не подтверждены.

### 21. Получить списки витрины по фильтру JSON

`POST /geograffee/api/project/GetMainPageList` · `frontend`

- JSON `ProjectMainPageListFilter` содержит `offset` (integer), `limit` (integer), `sort` (string / integer), `tagIds` (массив OpaqueId), `hasProductCards` (boolean), `onlyBooks` (boolean), `isLite` (boolean).
- Ответ `2XX`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Редактор применяет POST для чтения. Форма фильтра зависит от вкладки. Перечислены поля наблюдавшихся веток клиентского построителя.

### 22. Снять проект с участия в конкурсе

`POST /geograffee/api/project/NotParticipateCompetition` · `frontend`

- JSON `WithdrawProjectCompetitionRequest` содержит `projectId` (OpaqueId), `competitionId` (OpaqueId).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Редактор отдельно обрабатывает 403. Условия отказа не проверялись.

### 23. Отказаться от соавторства в проекте

`POST /geograffee/api/project/RefuseCoAuthorship` · `frontend`

- В части вызовов клиента встречается написание `/geograffee/api/Project/RefuseCoAuthorship`.
- JSON `ProjectKeyRequest` содержит `projectId` (OpaqueId).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Редактор показывает подтверждение и отдельно обрабатывает 400 и 500.

### 24. Обновить контекст проекта через одиночный маршрут

`POST /geograffee/api/project/UpdateContext` · `frontend`

- Схема тела неизвестна.
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Установлена регистрация метода. Тело запроса для UpdateContexts отдельно описано у множественного маршрута.

### 25. Изменить список контекстов проекта

`POST /geograffee/api/project/UpdateContexts` · `frontend`

- В части вызовов клиента встречается написание `/geograffee/api/Project/UpdateContexts`.
- JSON `ProjectContextsRequest` содержит `projectId` (OpaqueId), `contexts` (массив object), `contexts[].context` (string), `contexts[].operation` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- В переключателе редактора operation равно 1 при выборе контекста и 0 при снятии выбора.

### 26. Проекты в календарной выдаче

`GET /geograffee/api/project/GetCalendarProjects` · `verified`

- Query содержит `limit` (integer).
- Ответ `200`. Сервер вернул объект с paging и пустым data. Схема элемента data не проверена. Схема `object`.
- Анонимная проверка (`limit`) дала HTTP 200, `application/json`.

### 27. Сокращённая выдача витрины

`GET /geograffee/api/project/GetMainPageLite` · `verified`

- Query содержит `limit` (integer), `offset` (integer), `projectStatus` (массив integer).
- Ответ `200`. Объект с полями data и paging. Схема `ProjectSummaryPage`.
- Анонимная проверка (`limit`, `offset`, `projectStatus`) дала HTTP 200, `application/json`.
- В редакторе привязан к типу выдачи map. Конкретный фильтр зависит от вкладки.

### 28. Проекты по подпискам на теги

`GET /geograffee/api/project/GetSubscriptionTagsProjects` · `frontend`

- Query содержит `accountId` (OpaqueId), `page` (integer), `limit` (integer), `offset` (integer).
- Ответ `2XX`. Клиент забирает data и paging. Схема элементов data не установлена. Схема `object`.
- Анонимная проверка (`limit`) дала HTTP 400, `application/problem+json`.

### 29. Переключить защиту проекта

`POST /geograffee/api/Project/Protect` · `frontend`

- JSON `ProjectProtectionRequest` содержит `projectId` (OpaqueId), `action` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.

### 30. Передать проект в Artz

`POST /geograffee/api/Project/PushToArtz` · `frontend`

- Схема тела неизвестна.
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Клиентская фабрика регистрирует маршрут под именем AddByProject. Поля тела и эффект отдельно не проверены.

### 31. Назначить текущего пользователя куратором проекта

`POST /geograffee/api/Project/SetCurrentUserCuratorProject` · `frontend`

- JSON `ProjectKeyRequest` содержит `projectId` (OpaqueId).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- После вызова интерфейс добавляет текущий аккаунт в curatorsIdList.

### 32. Список используемых календарей проектов

`GET /geograffee/api/Project/GetUsedCalendarIds` · `frontend`

- Обнаруженный вызов клиента отправляется без query.
- Ответ `2XX`. Клиент читает JSON. Структура значения не установлена.
- Анонимная проверка (без query) дала HTTP 403, `application/problem+json`.

### 33. Список используемых коллекций проектов

`GET /geograffee/api/Project/GetUsedCollections` · `frontend`

- Обнаруженный вызов клиента отправляется без query.
- Ответ `2XX`. Клиент читает JSON. Структура значения не установлена.
- Анонимная проверка (без query) дала HTTP 403, `application/problem+json`.

### 34. Рейтинги проектов за период

`GET /geograffee/api/Project/RatingsForPeriod` · `frontend`

- Query содержит `date` (string), `type` (string / integer), `timeIntervalType` (string / integer), `page` (integer), `limit` (integer).
- Ответ `2XX`. Редактор читает data[].projectModel. Остальные поля не установлены. Схема `object`.
- Анонимная проверка (`limit`) дала HTTP 404, `application/problem+json`.
- Клиент подставляет page=1 и limit=10 при отсутствии значений. Формат date и диапазоны перечислений отдельно не подтверждены.

### 35. Переключить защиту книги

`POST /geograffee/api/Book/Protect` · `frontend`

- JSON `ProjectProtectionRequest` содержит `projectId` (OpaqueId), `action` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- В теле передаётся projectId карточки книги. Клиент отдельно обрабатывает HTTP 403.

### 36. Добавить или убрать карточки в книге

`POST /geograffee/api/Book/UpdateCardInfo` · `frontend`

- JSON `BookCardsRequest` содержит `bookId` (OpaqueId), `cards` (массив object), `cards[].cardId` (OpaqueId), `cards[].operation` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.

### 37. Установить режим оплаты книги

`POST /geograffee/api/Book/UpdatePaymentType` · `frontend`

- JSON `BookPaymentTypeRequest` содержит `bookId` (OpaqueId), `paymentType` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.

### 38. Добавить блок из карточки

`POST /longreads/api/post/AddByCard` · `frontend`

- JSON `PostFromCardRequest` содержит `cardId` (OpaqueId), `longreadId` (OpaqueId), `postId` (string), `position` (integer).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Редактор также передаёт postId входного блока, если он задан. Правила назначения ID нового блока не подтверждены.

### 39. Переключить защиту отдельного блока

`POST /longreads/api/post/protectSingle` · `frontend`

- JSON `PostProtectionRequest` содержит `postId` (OpaqueId), `action` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Редактор посылает action=0 для включения и action=1 для отключения защиты блока.

### 40. Прочитать лонгриды страны

`GET /longreads/api/Longread/GetLongreads` · `verified`

- Query содержит `countryId` (OpaqueId).
- Ответ `200`. Без countryId сервер вернул пустой JSON-массив. Клиент с countryId ищет элемент по longreadId. Схема `массив object`.
- Анонимная проверка (без query) дала HTTP 200, `application/json`.

### 41. Получить товары лонгрида

`GET /longreads/api/longread/GetProducts` · `verified`

- Query содержит `idLongread` (OpaqueId).
- Ответ `200`. Для проверенного публичного лонгрида получен пустой JSON-массив. Схема товара не проверена. Схема `массив произвольное JSON-значение`.
- Анонимная проверка (`idLongread`) дала HTTP 200, `application/json`.

### 42. Обновить товары лонгрида

`POST /longreads/api/longread/UpdateProducts` · `frontend`

- В части вызовов клиента встречается написание `/longreads/api/Longread/UpdateProducts`.
- JSON `LongreadProductsRequest` содержит `longreadId` (OpaqueId), `cards` (массив object), `cards[].cardId` (OpaqueId), `cards[].operation` (0 / 1).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Клиент читает JSON. Структура значения не установлена.

### 43. Получить теги по идентификаторам

`GET /tags/api/tags/GetTags` · `verified`

- В части вызовов клиента встречается написание `/tags/api/Tags/GetTags`.
- Query содержит `tagIds` (массив OpaqueId).
- Ответ `200`. Массив карточек тегов. Схема `массив TagSummary`.
- Анонимная проверка (`tagIds`) дала HTTP 200, `application/json`.

### 44. Получить теги по типам сущностей

`GET /tags/api/tags/GetTagsEntities` · `verified`

- Query содержит `entities` (массив string).
- Ответ `200`. С проверенным entities=project получен пустой JSON-массив. Клиент читает tagId, name и color из элементов. Схема `массив object`.
- Анонимная проверка (`entities`) дала HTTP 200, `application/json`.

### 45. Получить страницу списка тегов

`GET /tags/api/tags/GetTagsList` · `verified`

- В части вызовов клиента встречается написание `/tags/api/Tags/GetTagsList`.
- Query содержит `types` (integer), `limit` (integer).
- Ответ `200`. Объект с числом count и массивом data. Схема `TagListPage`.
- Анонимная проверка (`types`, `limit`) дала HTTP 200, `application/json`.
- В редакторе встречается types=2. Метод .lang() локализует ответ в клиенте и не добавляет query-параметр.

### 46. Получить владельцев тегов

`GET /tags/api/tags/GetTagsOwners` · `frontend`

- Параметры запроса не установлены.
- Ответ `200`. Формат успешного ответа не установлен.
- Анонимная проверка (без query) дала HTTP 200, `application/json`.
- Анонимный вызов без query вернул 200 без декодируемого JSON. Успешный ответ с полезной нагрузкой не установлен.

### 47. Поиск тегов через TagsSearch

`GET /tags/api/tags/TagsSearch` · `frontend`

- Параметры запроса не установлены.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Анонимная проверка (`key`, `limit`) дала HTTP 500, `application/json`.
- Метод зарегистрирован под именем SearchTags. Формат поискового запроса остаётся неизвестным.

### 48. Создать тег

`POST /tags/api/tags/AddTag` · `frontend`

- JSON `AddTagRequest` содержит `name` (массив LocalizedName), `groupId` (OpaqueId), `entityTypes` (массив string), `level` (integer), `point` (TagPoint), `point.name` (массив LocalizedName), `point.city` (произвольное JSON-значение), `point.country` (произвольное JSON-значение), `point.latitude` (number), `point.longitude` (number).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. В сценарии создания геотега интерфейс считает наличие tagId признаком успеха. Схема `object`.
- Поля восстановлены по форме геотега. В ней entityTypes содержит geotag и places. Другие типы отдельно не сверены.

### 49. Вызвать добавление записи индекса тега

`POST /tags/api/tags/AddTagIndex` · `frontend`

- Схема тела неизвестна.
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `2XX`. Формат успешного ответа не установлен.
- Подтверждена регистрация метода. Поля тела и эффект отдельно не проверены.

### 50. Обновить карточку тега

`POST /tags/api/tags/UpdateTag` · `frontend`

- JSON `UpdateTagRequest` содержит `tagId` (OpaqueId), `name` (массив LocalizedName), `description` (массив LocalizedName), `point` (TagPoint / null), `images` (массив MediaFile), `imageContainerId` (OpaqueId / null), `isPersonalized` (boolean), `personalzedAccountId` (OpaqueId).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `200`. Формат успешного ответа не установлен.
- Редактор берёт текущую карточку и накладывает изменения. В сценарии персонализации имя поля записано как personalzedAccountId. Клиент трактует 400 как конфликт имени.

### 51. Получить теги категорий

`GET /tags/api/Tags/GetCategoriesTags` · `frontend`

- Параметры запроса не установлены.
- Ответ `200`. Формат успешного ответа не установлен.
- Анонимная проверка (`limit`) дала HTTP 200, `text/plain`.
- При пробном анонимном запросе с limit=1 сервер вернул 200 и пустое тело text/plain. Применение параметра не подтверждено.

### 52. Фильтровать теги

`GET /tags/api/Tags/GetTagsByFilter` · `verified`

- Query содержит `groupIds` (массив OpaqueId), `appName` (string), `appContext` (string), `isEducation` (boolean), `isPersonalized` (boolean), `limit` (integer).
- Ответ `200`. Массив карточек тегов. Схема `массив TagSummary`.
- Анонимная проверка (`limit`) дала HTTP 200, `application/json`.

### 53. Получить персонализированный тег аккаунта

`GET /tags/api/Tags/GetPersonalizedTag` · `verified`

- Query содержит `accountId` (OpaqueId).
- Ответ `200`. Для проверенной публичной карточки аккаунта вернулся пустой массив. Клиент также обрабатывает один объект или null. Схема `массив TagSummary / TagSummary / null`.
- Анонимная проверка (`accountId`) дала HTTP 200, `application/json`.

### 54. Получить сокращённое дерево категорий тегов

`GET /tags/api/Tags/GetTagsTreeLite` · `verified`

- В части вызовов клиента встречается написание `/tags/api/tags/GetTagsTreeLite`.
- Query содержит `onlyCategories` (boolean), `status` (массив integer), `isHeaderIgnored` (boolean), `includeSubCategories` (boolean), `limit` (integer).
- Ответ `200`. Массив сокращённых карточек категорий. Схема `массив TagLiteCategory`.
- Анонимная проверка (`onlyCategories`, `status`, `isHeaderIgnored`, `includeSubCategories`, `limit`) дала HTTP 200, `application/json`.

### 55. Рейтинги тегов за период

`GET /tags/api/Tags/RatingsForPeriod` · `frontend`

- Query содержит `date` (string), `type` (string / integer), `timeIntervalType` (string / integer), `page` (integer), `limit` (integer).
- Ответ `2XX`. Клиент читает JSON. Структура значения не установлена.
- Анонимная проверка (`limit`) дала HTTP 404, `application/problem+json`.
- Клиент подставляет page=1 и limit=10 при отсутствии значений. Формат date и диапазоны перечислений отдельно не подтверждены.

### 56. Обновить каноничность и описания тега

`POST /tags/api/Tags/UpdateCanonical` · `frontend`

- Query содержит `tagId` (OpaqueId).
- JSON `UpdateTagCanonicalRequest` содержит `tagId` (OpaqueId), `canonicalInfo` (object), `canonicalInfo.isCanonical` (boolean), `canonicalInfo.contextInfos` (массив object), `canonicalInfo.contextInfos[].domain` (string), `canonicalInfo.contextInfos[].canonicalType` (integer), `descriptions` (массив object), `descriptions[].descriptionType` (integer), `descriptions[].position` (integer), `descriptions[].description` (массив LocalizedName), `descriptions[].dateCreate` (string), `descriptions[].dateUpdate` (string), `descriptions[].contextId` (OpaqueId), `descriptions[].contexts` (массив произвольное JSON-значение).
- Операция изменяет состояние. Серверный эффект в этой проверке не запускался.
- Ответ `200`. Формат успешного ответа не установлен.
- Редактор указывает один и тот же tagId в query и JSON. Допустимые значения canonicalType и descriptionType полностью не установлены.

## 9. Источники и проверка

- [Публичный редактор DEZIIIGN](https://pro.deziiign.com/)
- [Настройка локального MCP](README.md)
- [Клиент проектов и блоков](hsedesign_mcp/site.py)
- [Каталоги проектов и тегов](hsedesign_mcp/discovery.py)
- [Реализация TUS](hsedesign_mcp/upload.py)
- [Объекты блоков и контроль ревизии](hsedesign_mcp/assembly.py)
- [Интерфейс MCP](hsedesign_mcp/server.py)
- [Стандарт OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0.html)

Схемы основных операций сверены со снимком семи глав и карточками проекта. Для раздела 8 использованы клиентские вызовы и выборка анонимных чтений от 1 декабря 2026 года. Операции записи занесены по коду клиента. Спецификация не воспроизводит клиентские токены, реальные ID пользователя и тела приватных проектов.

## 10. Полный OpenAPI 3.1

Блок YAML включает все операции, параметры, тела запросов и доступные схемы ответов. Чтобы загрузить спецификацию в инструмент OpenAPI, скопируй содержимое блока в файл `DEZIIIGN.openapi.yaml`.

```yaml
openapi: 3.1.0
info:
  title: DEZIIIGN / HSE Books HTTP API
  version: 2026.12.01
  description: Рабочая спецификация книг, проектов, лонгридов, медиа и PDF. Публичный контракт поставщика не найден.
    Уровень проверки каждого метода указан в x-evidence.
servers:
- url: https://api.mediiia.ru
security:
- BearerAuth: []
x-evidence-levels:
  verified: Запрос или ответ проверен на собственной книге или публичном проекте.
  client: Контракт зафиксирован в локальном клиенте. Отдельная проверка в этой сессии не проводилась.
  frontend: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
  draft-rejected: Проверен отказ на черновике. Успешный экспорт опубликованной главы не проверялся.
paths:
  /connect/userinfo:
    get:
      operationId: getUserInfo
      summary: Прочитать идентификатор текущего аккаунта
      tags:
      - Вход
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      servers:
      - url: https://auth.mediiia.ru
      responses:
        2XX:
          description: Данные пользователя в текущей сессии.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/UserInfo'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/Get:
    get:
      operationId: getProject
      summary: Прочитать карточку проекта или главы
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: idProject
        in: query
        required: true
        schema:
          $ref: '#/components/schemas/ProjectId'
      responses:
        2XX:
          description: Карточка проекта.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Project'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/GetList:
    get:
      operationId: listProjects
      summary: Получить страницу проектов или глав книги
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Редактор книги использует
        bookId, projectFilter=8, isLite=false, isContextIgnored=true. Локальный каталог использует projectFilter=1,
        isContextIgnored=true, onlyAuthors=false и projectStatus. Для своих проектов добавляется authorIds, для
        публичного списка по тегу — tagIds. Параметры перечислены для разных режимов.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: page
        in: query
        required: false
        schema:
          type: integer
          minimum: 1
      - name: limit
        in: query
        required: false
        schema:
          type: integer
          minimum: 1
      - name: projectStatus
        in: query
        required: false
        schema:
          type: integer
      - name: projectFilter
        in: query
        required: false
        schema:
          type: integer
      - name: isLite
        in: query
        required: false
        schema:
          type: boolean
      - name: isContextIgnored
        in: query
        required: false
        schema:
          type: boolean
      - name: onlyAuthors
        in: query
        required: false
        schema:
          type: boolean
      - name: bookId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      - name: authorIds
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      - name: tagIds
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      responses:
        2XX:
          description: Список data. Для каталога зафиксирована структура paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/AutoCompletePaging:
    get:
      operationId: searchProjects
      summary: Искать по названию опубликованного проекта
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security: []
      parameters:
      - name: key
        in: query
        required: true
        schema:
          type: string
      - name: projectStatus
        in: query
        required: true
        schema:
          type: integer
          example: 1
      - name: page
        in: query
        required: false
        schema:
          type: integer
          minimum: 1
      - name: limit
        in: query
        required: false
        schema:
          type: integer
          minimum: 1
      responses:
        2XX:
          description: Результаты и пагинация.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/Add:
    post:
      operationId: createProject
      summary: Создать отдельный проект-черновик
      tags:
      - Проекты
      x-evidence: client
      description: Контракт зафиксирован в локальном клиенте. Отдельная проверка в этой сессии не проводилась.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateProject'
      x-mutates-state: true
      responses:
        2XX:
          description: Назначенный projectId. Локальный клиент принимает JSON-строку или текст.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectId'
            text/plain:
              schema:
                $ref: '#/components/schemas/ProjectId'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/Update:
    post:
      operationId: updateProject
      summary: Обновить карточку проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор отправляет
        объект карточки. Обязательные поля и частичная запись не проверены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Project'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/UpdateStatus:
    get:
      operationId: updateProjectStatus
      summary: Изменить статус проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Несмотря на
        GET, операция изменяет состояние. Код 0 использован интерфейсом для возврата в черновики. Переходы и публикация
        не проверялись.
      parameters:
      - name: projectId
        in: query
        required: true
        schema:
          $ref: '#/components/schemas/ProjectId'
      - name: projectStatus
        in: query
        required: true
        schema:
          type: integer
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/Project/UpdateTagsForProject:
    post:
      operationId: updateProjectTags
      summary: Изменить набор тегов проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор формирует
        tagsToChange как список ID из нового значения поля. Серверный эффект отдельно не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TagUpdate'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/Get:
    get:
      operationId: getBook
      summary: Прочитать метаданные книги
      tags:
      - Книги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: id
        in: query
        required: true
        schema:
          $ref: '#/components/schemas/OpaqueId'
      responses:
        2XX:
          description: Карточка книги.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Book'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/GetList:
    get:
      operationId: listBooks
      summary: Запросить список книг
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиент сериализует
        фильтры в query-string. Состав фильтров в этой проверке не установлен.
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/GetBookTags:
    get:
      operationId: listBookTags
      summary: Запросить теги книг
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Состав параметров
        редактора не установлен.
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/Add:
    post:
      operationId: createBook
      summary: Создать книгу
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateBook'
      x-mutates-state: true
      responses:
        2XX:
          description: Клиент ожидает ID из JSON-ответа.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OpaqueId'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/Update:
    post:
      operationId: updateBook
      summary: Обновить метаданные книги
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор читает
        объект книги и обновляет title, coAuthorIds, tagIds, bibliographyLink, publisher и isProtected.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Book'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/book/UpdateStatus:
    post:
      operationId: updateBookStatus
      summary: Изменить статус книги
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. В UI встречаются
        1 для открытой публикации и 10 для доступа по ссылке. Публикация книги через интерфейс также затрагивает
        главы.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BookStatus'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/Book/UpdatePublishAvailability:
    post:
      operationId: updateBookAvailability
      summary: Изменить доступность книги
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BookAvailability'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/AddBookInfo:
    post:
      operationId: attachChapter
      summary: Присоединить проект как главу
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. В редакторе
        bookChapterNumber=0 для добавления. После HTTP-успеха перечитайте состояние. Контракт ответа операции
        сохранения не фиксируется как подтверждение записи.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Membership'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/UpdateBookInfo:
    post:
      operationId: moveChapter
      summary: Переставить главу
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор передаёт
        целевой порядковый номер начиная с 1. После HTTP-успеха перечитайте состояние. Контракт ответа операции
        сохранения не фиксируется как подтверждение записи.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Membership'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/RemoveBookInfo:
    post:
      operationId: detachChapter
      summary: Отсоединить главу
      tags:
      - Книги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Проверено с bookChapterNumber=0.
        Проект главы и блоки остались самостоятельным черновиком. После HTTP-успеха перечитайте состояние. Контракт
        ответа операции сохранения не фиксируется как подтверждение записи.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Membership'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/GetMany:
    get:
      operationId: listPosts
      summary: Прочитать блоки лонгрида
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: idLongread
        in: query
        required: true
        schema:
          $ref: '#/components/schemas/OpaqueId'
      - name: idUser
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
        description: Локальный клиент передаёт authorId. Редактор в запросе счётчика опускает параметр.
      responses:
        2XX:
          description: Массив блоков. Для печати и редактирования сортировать по position.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Post'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/Get:
    get:
      operationId: getPost
      summary: Прочитать один блок
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: idPost
        in: query
        required: true
        schema:
          $ref: '#/components/schemas/OpaqueId'
      responses:
        2XX:
          description: Редактор ожидает JSON объекта блока.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Post'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/Add:
    post:
      operationId: addPost
      summary: Добавить блок в лонгрид
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/NewPost'
      x-mutates-state: true
      responses:
        2XX:
          description: Серверный ID нового блока. Локальный клиент принимает JSON-строку или текст.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OpaqueId'
            text/plain:
              schema:
                $ref: '#/components/schemas/OpaqueId'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/Update:
    post:
      operationId: updatePost
      summary: Обновить полный объект блока
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. После HTTP-успеха перечитайте
        состояние. Контракт ответа операции сохранения не фиксируется как подтверждение записи.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdatedPost'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/Delete:
    post:
      operationId: deletePost
      summary: Удалить блок
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. После HTTP-успеха перечитайте
        состояние. Контракт ответа операции сохранения не фиксируется как подтверждение записи.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PostKey'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/IncrementPosition:
    post:
      operationId: incrementPostPosition
      summary: Сдвинуть блок относительно текущего места
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. newPosition — относительное
        смещение, отрицательное вверх. Передавать целевой индекс напрямую нельзя.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PositionChange'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/UpdatePosition:
    post:
      operationId: updatePostPosition
      summary: Установить позицию блока альтернативным методом
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор передаёт
        поле newPosition. Семантика абсолютной позиции на сервере отдельно не проверена.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PositionChange'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/post/MovePost:
    post:
      operationId: movePostToLongread
      summary: Перенести блок между лонгридами
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/MovePostRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /longreads/api/Longread/Update:
    post:
      operationId: updateLongread
      summary: Обновить настройки лонгрида
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор отправляет
        текущий объект лонгрида, меняя viewType, а в отдельных режимах isPaidContent и limitContentCount.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UnknownObject'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /tags/api/tags/GetTagsTree:
    get:
      operationId: listTagTree
      summary: Получить дерево тегов
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security: []
      parameters:
      - name: search
        in: query
        required: true
        schema:
          type: string
      - name: lang
        in: query
        required: true
        schema:
          type: string
          example: ru
      - name: status
        in: query
        required: true
        schema:
          type: integer
          example: 0
      - name: isHeaderIgnored
        in: query
        required: true
        schema:
          type: boolean
          example: true
      responses:
        2XX:
          description: Корневые теги с additionalTags.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Tag'
        default:
          $ref: '#/components/responses/UnknownFailure'
  /tags/api/tags/GetTag:
    get:
      operationId: getTag
      summary: Запросить карточку тега
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Точное имя
        query-параметра не установлено.
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/UploadFiles/Upload:
    post:
      operationId: attachCover
      summary: Назначить загруженный файл обложкой
      tags:
      - Медиа
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Проверьте titleImages
        в карточке. Готовый вариант может получить другой fileId.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CoverUpload'
      x-mutates-state: true
      responses:
        2XX:
          description: Запрос принят. Формат тела ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/Project/PrintPdf:
    post:
      operationId: requestProjectPdf
      summary: Запросить штатный PDF главы
      tags:
      - PDF
      x-evidence: draft-rejected
      description: Проверен отказ на черновике. Успешный экспорт опубликованной главы не проверялся. Штатная процедура
        для опубликованной работы. Запрос создаёт задание печати, но не публикует проект.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PrintPdfRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Редактор ожидает список результатов или заданий.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AcceptedPdfJobs'
        '400':
          description: На проверенном черновике сервер ответил Project must be published.
          content:
            text/plain:
              schema:
                const: Project must be published
        default:
          $ref: '#/components/responses/UnknownFailure'
  /upload/:
    post:
      operationId: createTusUpload
      summary: Создать TUS-сессию загрузки
      tags:
      - Медиа
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security: []
      servers:
      - url: https://uploader.mediiia.ru
      parameters:
      - name: Tus-Resumable
        in: header
        required: true
        schema:
          const: 1.0.0
      - name: Upload-Length
        in: header
        required: true
        schema:
          type: integer
          minimum: 0
      - name: Upload-Metadata
        in: header
        required: true
        schema:
          type: string
      x-mutates-state: true
      responses:
        '201':
          description: Сессия создана.
          headers:
            Location:
              schema:
                type: string
            Tus-Resumable:
              schema:
                const: 1.0.0
        default:
          $ref: '#/components/responses/UnknownFailure'
  /upload/{uploadId}:
    head:
      operationId: getTusOffset
      summary: Сверить смещение и полный размер файла
      tags:
      - Медиа
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security: []
      servers:
      - url: https://uploader.mediiia.ru
      parameters:
      - name: Tus-Resumable
        in: header
        required: true
        schema:
          const: 1.0.0
      - name: uploadId
        in: path
        required: true
        schema:
          type: string
          pattern: ^[0-9a-fA-F]{32}$
      responses:
        '200':
          description: Смещение и длина.
          headers:
            Upload-Offset:
              schema:
                type: integer
                minimum: 0
            Upload-Length:
              schema:
                type: integer
                minimum: 0
        '204':
          description: TUS допускает ответ без тела.
          headers:
            Upload-Offset:
              schema:
                type: integer
                minimum: 0
            Upload-Length:
              schema:
                type: integer
                minimum: 0
        '404':
          description: Сессия не найдена.
        '410':
          description: Сессия истекла.
        default:
          $ref: '#/components/responses/UnknownFailure'
    patch:
      operationId: appendTusBytes
      summary: Добавить байты к TUS-загрузке
      tags:
      - Медиа
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security: []
      servers:
      - url: https://uploader.mediiia.ru
      parameters:
      - name: Tus-Resumable
        in: header
        required: true
        schema:
          const: 1.0.0
      - name: uploadId
        in: path
        required: true
        schema:
          type: string
          pattern: ^[0-9a-fA-F]{32}$
      - name: Upload-Offset
        in: header
        required: true
        schema:
          type: integer
          minimum: 0
      requestBody:
        required: true
        content:
          application/offset+octet-stream:
            schema:
              type: string
              format: binary
      x-mutates-state: true
      responses:
        '204':
          description: Байты приняты.
          headers:
            Upload-Offset:
              schema:
                type: integer
                minimum: 0
        '409':
          description: Смещение не совпадает. Перечитайте HEAD.
        default:
          $ref: '#/components/responses/UnknownFailure'
  /{mediaPath}:
    get:
      operationId: getCdnImage
      summary: Скачать готовый файл с CDN
      tags:
      - Медиа
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Абсолютный адрес берите
        из объекта файла. Для относительного URL используйте CDN. Bearer отправлять не требуется.
      security: []
      servers:
      - url: https://files.mediiia.ru
      parameters:
      - name: mediaPath
        in: path
        required: true
        schema:
          type: string
        description: Вложенный путь берётся из url ответа. Сохраняйте разделители / при формировании URL.
      responses:
        '200':
          description: Данные медиа.
          content:
            image/jpeg:
              schema:
                type: string
                format: binary
            image/png:
              schema:
                type: string
                format: binary
            image/gif:
              schema:
                type: string
                format: binary
        default:
          $ref: '#/components/responses/UnknownFailure'
  /geograffee/api/project/AutoComplete:
    get:
      operationId: autoCompleteCompetitionProjects
      summary: Автодополнение по названиям проектов
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Интерфейс конкурса передаёт
        key и competitionIds. Общий поиск проверен с key и limit.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: key
        in: query
        required: false
        schema:
          type: string
      - name: competitionIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/ProjectSummary'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - key
        - limit
        anonymous: true
  /geograffee/api/project/AutoCompleteChapters:
    get:
      operationId: autoCompleteProjectChapters
      summary: Автодополнение по главам
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query: []
        anonymous: true
  /geograffee/api/project/GetCollectionByAuthorId:
    get:
      operationId: getProjectsByAuthorCollection
      summary: Коллекция проектов автора
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query:
        - idAuthor
        anonymous: true
  /geograffee/api/project/GetCollectionByCompetitionId:
    get:
      operationId: getProjectsByCompetitionCollection
      summary: Коллекция проектов конкурса
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      parameters:
      - name: idCompetition
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      - name: projectStatus
        in: query
        required: false
        schema:
          type: integer
          example: 1
      - name: projectFilter
        in: query
        required: false
        schema:
          type: integer
          example: 1
      x-mutates-state: false
      responses:
        2XX:
          description: Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/ProjectSummary'
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 38815.2754c81a.chunk.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 404
        media: text/plain
        query: []
        anonymous: true
  /geograffee/api/project/GetCollectionBySeasonId:
    get:
      operationId: getProjectsBySeasonCollection
      summary: Коллекция проектов сезона
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query: []
        anonymous: true
  /geograffee/api/project/GetCollectionByTagId:
    get:
      operationId: getProjectsByTagCollection
      summary: Коллекция проектов по тегу
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query:
        - idTag
        anonymous: true
  /geograffee/api/project/GetCollectionByTeamId:
    get:
      operationId: getProjectsByTeamCollection
      summary: Коллекция проектов команды
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query: []
        anonymous: true
  /geograffee/api/project/GetListForAuthorIdsAndProjectIds:
    get:
      operationId: getProjectsForAuthorOrProjectIds
      summary: Выборка карточек по списку ID
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. Проверена выборка по
        projectIds. Режим выборки по авторам упоминается в имени метода. Имена параметров этого режима не установлены.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: projectIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: appNameIgnore
        in: query
        required: false
        schema:
          type: boolean
      - name: isContextIgnored
        in: query
        required: false
        schema:
          type: boolean
      - name: isLite
        in: query
        required: false
        schema:
          type: boolean
      - name: onlyAuthors
        in: query
        required: false
        schema:
          type: boolean
      x-mutates-state: false
      responses:
        '200':
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-frontend-path: /geograffee/api/Project/GetListForAuthorIdsAndProjectIds
      x-live-check:
        status: 200
        media: application/json
        query:
        - projectIds
        - appNameIgnore
        - isContextIgnored
        - isLite
        - onlyAuthors
        anonymous: true
  /geograffee/api/project/GetListLiteModal:
    get:
      operationId: getLiteProjectListForModal
      summary: Сокращённая выдача проектов для окна выбора
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - limit
        anonymous: true
  /geograffee/api/project/GetMainPage:
    get:
      operationId: getProjectMainPage
      summary: Выдача проектов для витрины
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: offset
        in: query
        required: false
        schema:
          type: integer
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      - name: sort
        in: query
        required: false
        schema:
          type:
          - string
          - integer
      - name: tagIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: hasProductCards
        in: query
        required: false
        schema:
          type: boolean
      - name: onlyBooks
        in: query
        required: false
        schema:
          type: boolean
      - name: isLite
        in: query
        required: false
        schema:
          type: boolean
      - name: projectStatus
        in: query
        required: false
        schema:
          type: array
          items:
            type: integer
        style: form
        explode: true
      x-mutates-state: false
      responses:
        '200':
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - limit
        - offset
        - projectStatus
        - isLite
        anonymous: true
  /geograffee/api/project/GetOtherProjectsForTag:
    get:
      operationId: getOtherProjectsForTag
      summary: Другие проекты с тем же тегом
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: tagIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: excludeProjectIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: globalTypes
        in: query
        required: false
        schema:
          type: array
          items:
            type: string
        style: form
        explode: true
      - name: projectStatus
        in: query
        required: false
        schema:
          type: array
          items:
            type: integer
        style: form
        explode: true
      - name: isLite
        in: query
        required: false
        schema:
          type: boolean
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      - name: contexts
        in: query
        required: false
        schema:
          type: array
          items:
            type: string
        style: form
        explode: true
      - name: isContextIgnored
        in: query
        required: false
        schema:
          type: boolean
      - name: requiredTagIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      x-mutates-state: false
      responses:
        '200':
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - tagIds
        - excludeProjectIds
        - projectStatus
        - isLite
        - limit
        anonymous: true
  /geograffee/api/project/GetParticipateCompetitions:
    get:
      operationId: getParticipatingCompetitions
      summary: Конкурсы или практики с участием пользователя
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      parameters:
      - name: isPractice
        in: query
        required: false
        schema:
          type: boolean
      x-mutates-state: false
      responses:
        2XX:
          description: Редактор читает totalProjectsCount. Остальные поля не установлены.
          content:
            application/json:
              schema:
                type: object
                additionalProperties: true
                properties:
                  totalProjectsCount:
                    type: integer
        '403':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 403
        media: application/problem+json
        query:
        - isPractice
        anonymous: true
  /geograffee/api/project/GetProjectsByCompetition:
    get:
      operationId: getCompetitionProjects
      summary: Проекты конкретного конкурса
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      parameters:
      - name: competitionId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент берёт первый элемент массива. Схема элемента не установлена.
          content:
            application/json:
              schema:
                type: array
                items: {}
        '403':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: pkg..pnpm.a34c8a35.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 403
        media: application/problem+json
        query: []
        anonymous: true
  /geograffee/api/project/GetProjectsByFilter:
    get:
      operationId: getProjectsByFilter
      summary: Фильтр проектов
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. На странице
        исследования клиент сериализует объект фильтра в query. Поля конкретной формы не установлены.
      x-mutates-state: false
      responses:
        2XX:
          description: Массив карточек с projectId. Приведены поля, общие для полной и сокращённой карточки.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/ProjectSummary'
        '500':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 38815.2754c81a.chunk.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-frontend-path: /geograffee/api/Project/GetProjectsByFilter
      x-live-check:
        status: 500
        media: text/plain
        query:
        - tagIds
        - projectStatus
        - limit
        anonymous: true
  /geograffee/api/project/GetProjectTags:
    get:
      operationId: getTagsOfProjects
      summary: Теги проектов
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Обёртка редактора
        передаёт объект фильтра. Запрос с набором полей из x-live-check вернул 200. Форма результата и применение
        фильтров не подтверждены.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: tagIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: projectStatus
        in: query
        required: false
        schema:
          type: array
          items:
            type: integer
        style: form
        explode: true
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 200
        media: application/json
        query:
        - tagIds
        - projectStatus
        - limit
        anonymous: true
  /geograffee/api/project/GetSimilar:
    get:
      operationId: getSimilarProjects
      summary: Похожие проекты
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query:
        - idProject
        anonymous: true
  /geograffee/api/project/GetSimilarByCoordinate:
    get:
      operationId: getSimilarProjectsByCoordinate
      summary: Похожие проекты по координатам
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query: []
        anonymous: true
  /geograffee/api/project/GetSubscriptionProjects:
    get:
      operationId: getSubscriptionProjects
      summary: Лента проектов по подпискам
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиент сериализует
        объект фильтра в query. Состав объекта не установлен.
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        '400':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 400
        media: application/problem+json
        query:
        - limit
        anonymous: true
  /geograffee/api/project/GetTagsProjects:
    get:
      operationId: getProjectsByTags
      summary: Проекты по тегам
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 404
        media: text/plain
        query:
        - tagIds
        - limit
        anonymous: true
  /geograffee/api/project/Crop:
    post:
      operationId: cropProjectCover
      summary: Применить обрезку обложки проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиент отправляет
        и height, и heigth с одинаковым значением. Система координат и форматы для других библиотек не подтверждены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectCropRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 80147.943611ba.chunk.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/project/GetMainPageList:
    post:
      operationId: getProjectMainPageList
      summary: Получить списки витрины по фильтру JSON
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор применяет
        POST для чтения. Форма фильтра зависит от вкладки. Перечислены поля наблюдавшихся веток клиентского построителя.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectMainPageListFilter'
      x-mutates-state: false
      responses:
        2XX:
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
  /geograffee/api/project/NotParticipateCompetition:
    post:
      operationId: withdrawProjectFromCompetition
      summary: Снять проект с участия в конкурсе
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор отдельно
        обрабатывает 403. Условия отказа не проверялись.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WithdrawProjectCompetitionRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 27280.01c3a2a3.chunk.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/project/RefuseCoAuthorship:
    post:
      operationId: refuseProjectCoAuthorship
      summary: Отказаться от соавторства в проекте
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор показывает
        подтверждение и отдельно обрабатывает 400 и 500.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectKeyRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-frontend-path: /geograffee/api/Project/RefuseCoAuthorship
  /geograffee/api/project/UpdateContext:
    post:
      operationId: updateProjectContext
      summary: Обновить контекст проекта через одиночный маршрут
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Установлена
        регистрация метода. Тело запроса для UpdateContexts отдельно описано у множественного маршрута.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UnknownObject'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/project/UpdateContexts:
    post:
      operationId: updateProjectContexts
      summary: Изменить список контекстов проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. В переключателе
        редактора operation равно 1 при выборе контекста и 0 при снятии выбора.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectContextsRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 80147.943611ba.chunk.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-frontend-path: /geograffee/api/Project/UpdateContexts
  /geograffee/api/project/GetCalendarProjects:
    get:
      operationId: getCalendarProjects
      summary: Проекты в календарной выдаче
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Сервер вернул объект с paging и пустым data. Схема элемента data не проверена.
          content:
            application/json:
              schema:
                type: object
                additionalProperties: true
                properties:
                  paging:
                    $ref: '#/components/schemas/Paging'
                  data:
                    type: array
                    items: {}
                required:
                - paging
                - data
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - limit
        anonymous: true
  /geograffee/api/project/GetMainPageLite:
    get:
      operationId: getMainPageLite
      summary: Сокращённая выдача витрины
      tags:
      - Проекты
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. В редакторе привязан
        к типу выдачи map. Конкретный фильтр зависит от вкладки.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      - name: offset
        in: query
        required: false
        schema:
          type: integer
      - name: projectStatus
        in: query
        required: false
        schema:
          type: array
          items:
            type: integer
        style: form
        explode: true
      x-mutates-state: false
      responses:
        '200':
          description: Объект с полями data и paging.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectSummaryPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - limit
        - offset
        - projectStatus
        anonymous: true
  /geograffee/api/project/GetSubscriptionTagsProjects:
    get:
      operationId: getProjectsFromTagSubscriptions
      summary: Проекты по подпискам на теги
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      parameters:
      - name: accountId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      - name: page
        in: query
        required: false
        schema:
          type: integer
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      - name: offset
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент забирает data и paging. Схема элементов data не установлена.
          content:
            application/json:
              schema:
                type: object
                additionalProperties: true
                properties:
                  data:
                    type: array
                    items: {}
                  paging:
                    $ref: '#/components/schemas/Paging'
        '400':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 400
        media: application/problem+json
        query:
        - limit
        anonymous: true
  /geograffee/api/Project/Protect:
    post:
      operationId: protectProject
      summary: Переключить защиту проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectProtectionRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 19833.cef6d622.chunk.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/Project/PushToArtz:
    post:
      operationId: pushProjectToArtz
      summary: Передать проект в Artz
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиентская
        фабрика регистрирует маршрут под именем AddByProject. Поля тела и эффект отдельно не проверены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UnknownObject'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/Project/SetCurrentUserCuratorProject:
    post:
      operationId: setCurrentUserAsProjectCurator
      summary: Назначить текущего пользователя куратором проекта
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. После вызова
        интерфейс добавляет текущий аккаунт в curatorsIdList.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectKeyRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/Project/GetUsedCalendarIds:
    get:
      operationId: getUsedProjectCalendarIds
      summary: Список используемых календарей проектов
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        '403':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Обнаруженный вызов клиента отправляется без query.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 403
        media: application/problem+json
        query: []
        anonymous: true
  /geograffee/api/Project/GetUsedCollections:
    get:
      operationId: getUsedProjectCollections
      summary: Список используемых коллекций проектов
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        '403':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Обнаруженный вызов клиента отправляется без query.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 403
        media: application/problem+json
        query: []
        anonymous: true
  /geograffee/api/Project/RatingsForPeriod:
    get:
      operationId: getProjectRatingsForPeriod
      summary: Рейтинги проектов за период
      tags:
      - Проекты
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиент подставляет
        page=1 и limit=10 при отсутствии значений. Формат date и диапазоны перечислений отдельно не подтверждены.
      parameters:
      - name: date
        in: query
        required: false
        schema:
          type: string
      - name: type
        in: query
        required: false
        schema:
          type:
          - string
          - integer
      - name: timeIntervalType
        in: query
        required: false
        schema:
          type:
          - string
          - integer
      - name: page
        in: query
        required: false
        schema:
          type: integer
          example: 1
      - name: limit
        in: query
        required: false
        schema:
          type: integer
          example: 10
      x-mutates-state: false
      responses:
        2XX:
          description: Редактор читает data[].projectModel. Остальные поля не установлены.
          content:
            application/json:
              schema:
                type: object
                additionalProperties: true
                properties:
                  data:
                    type: array
                    items:
                      type: object
                      additionalProperties: true
                      properties:
                        projectModel:
                          $ref: '#/components/schemas/ProjectSummary'
                  paging:
                    $ref: '#/components/schemas/Paging'
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 404
        media: application/problem+json
        query:
        - limit
        anonymous: true
  /geograffee/api/Book/Protect:
    post:
      operationId: protectBook
      summary: Переключить защиту книги
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. В теле передаётся
        projectId карточки книги. Клиент отдельно обрабатывает HTTP 403.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProjectProtectionRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/Book/UpdateCardInfo:
    post:
      operationId: updateBookCards
      summary: Добавить или убрать карточки в книге
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BookCardsRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: pkg..pnpm.a34c8a35.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /geograffee/api/Book/UpdatePaymentType:
    post:
      operationId: updateBookPaymentType
      summary: Установить режим оплаты книги
      tags:
      - Книги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BookPaymentTypeRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: 19833.cef6d622.chunk.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /longreads/api/post/AddByCard:
    post:
      operationId: addPostByCard
      summary: Добавить блок из карточки
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор также
        передаёт postId входного блока, если он задан. Правила назначения ID нового блока не подтверждены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PostFromCardRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: pkg..pnpm.a34c8a35.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /longreads/api/post/protectSingle:
    post:
      operationId: protectSinglePost
      summary: Переключить защиту отдельного блока
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор посылает
        action=0 для включения и action=1 для отключения защиты блока.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PostProtectionRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: pkg..pnpm.a34c8a35.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /longreads/api/Longread/GetLongreads:
    get:
      operationId: getCountryLongreads
      summary: Прочитать лонгриды страны
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: countryId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      x-mutates-state: false
      responses:
        '200':
          description: Без countryId сервер вернул пустой JSON-массив. Клиент с countryId ищет элемент по longreadId.
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  additionalProperties: true
                  properties:
                    longreadId:
                      $ref: '#/components/schemas/OpaqueId'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: pkg..pnpm.a34c8a35.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query: []
        anonymous: true
  /longreads/api/longread/GetProducts:
    get:
      operationId: getLongreadProducts
      summary: Получить товары лонгрида
      tags:
      - Блоки
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: idLongread
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      x-mutates-state: false
      responses:
        '200':
          description: Для проверенного публичного лонгрида получен пустой JSON-массив. Схема товара не проверена.
          content:
            application/json:
              schema:
                type: array
                items: {}
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - idLongread
        anonymous: true
  /longreads/api/longread/UpdateProducts:
    post:
      operationId: updateLongreadProducts
      summary: Обновить товары лонгрида
      tags:
      - Блоки
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/LongreadProductsRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-frontend-path: /longreads/api/Longread/UpdateProducts
  /tags/api/tags/GetTags:
    get:
      operationId: getTagsByIds
      summary: Получить теги по идентификаторам
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: tagIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      x-mutates-state: false
      responses:
        '200':
          description: Массив карточек тегов.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/TagSummary'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-frontend-path: /tags/api/Tags/GetTags
      x-live-check:
        status: 200
        media: application/json
        query:
        - tagIds
        anonymous: true
  /tags/api/tags/GetTagsEntities:
    get:
      operationId: getTagsForEntities
      summary: Получить теги по типам сущностей
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: entities
        in: query
        required: false
        schema:
          type: array
          items:
            type: string
        style: form
        explode: true
      x-mutates-state: false
      responses:
        '200':
          description: С проверенным entities=project получен пустой JSON-массив. Клиент читает tagId, name и
            color из элементов.
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  additionalProperties: true
                  properties:
                    tagId:
                      $ref: '#/components/schemas/OpaqueId'
                    name:
                      $ref: '#/components/schemas/Title'
                    color:
                      anyOf:
                      - type: string
                      - type: 'null'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - entities
        anonymous: true
  /tags/api/tags/GetTagsList:
    get:
      operationId: getTagsList
      summary: Получить страницу списка тегов
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте. В редакторе встречается
        types=2. Метод .lang() локализует ответ в клиенте и не добавляет query-параметр.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: types
        in: query
        required: false
        schema:
          type: integer
          example: 2
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Объект с числом count и массивом data.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/TagListPage'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: 80147.943611ba.chunk.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-frontend-path: /tags/api/Tags/GetTagsList
      x-live-check:
        status: 200
        media: application/json
        query:
        - types
        - limit
        anonymous: true
  /tags/api/tags/GetTagsOwners:
    get:
      operationId: getTagsOwners
      summary: Получить владельцев тегов
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Анонимный вызов
        без query вернул 200 без декодируемого JSON. Успешный ответ с полезной нагрузкой не установлен.
      security:
      - {}
      - BearerAuth: []
      x-mutates-state: false
      responses:
        '200':
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 200
        media: application/json
        query: []
        anonymous: true
  /tags/api/tags/TagsSearch:
    get:
      operationId: searchTagsLegacy
      summary: Поиск тегов через TagsSearch
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Метод зарегистрирован
        под именем SearchTags. Формат поискового запроса остаётся неизвестным.
      x-mutates-state: false
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        '500':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 500
        media: application/json
        query:
        - key
        - limit
        anonymous: true
  /tags/api/tags/AddTag:
    post:
      operationId: addTag
      summary: Создать тег
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Поля восстановлены
        по форме геотега. В ней entityTypes содержит geotag и places. Другие типы отдельно не сверены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/AddTagRequest'
      x-mutates-state: true
      responses:
        2XX:
          description: В сценарии создания геотега интерфейс считает наличие tagId признаком успеха.
          content:
            application/json:
              schema:
                type: object
                additionalProperties: true
                properties:
                  tagId:
                    $ref: '#/components/schemas/OpaqueId'
                required:
                - tagId
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
  /tags/api/tags/AddTagIndex:
    post:
      operationId: addTagIndex
      summary: Вызвать добавление записи индекса тега
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Подтверждена
        регистрация метода. Поля тела и эффект отдельно не проверены.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UnknownObject'
      x-mutates-state: true
      responses:
        2XX:
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /tags/api/tags/UpdateTag:
    post:
      operationId: updateTag
      summary: Обновить карточку тега
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор берёт
        текущую карточку и накладывает изменения. В сценарии персонализации имя поля записано как personalzedAccountId.
        Клиент трактует 400 как конфликт имени.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateTagRequest'
      x-mutates-state: true
      responses:
        '200':
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
  /tags/api/Tags/GetCategoriesTags:
    get:
      operationId: getCategoriesTags
      summary: Получить теги категорий
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. При пробном
        анонимном запросе с limit=1 сервер вернул 200 и пустое тело text/plain. Применение параметра не подтверждено.
      security:
      - {}
      - BearerAuth: []
      x-mutates-state: false
      responses:
        '200':
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: ui.a95912bc.js
      x-request-coverage: Параметры запроса не установлены.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
      x-live-check:
        status: 200
        media: text/plain
        query:
        - limit
        anonymous: true
  /tags/api/Tags/GetTagsByFilter:
    get:
      operationId: getTagsByFilter
      summary: Фильтровать теги
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: groupIds
        in: query
        required: false
        schema:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        style: form
        explode: true
      - name: appName
        in: query
        required: false
        schema:
          type: string
      - name: appContext
        in: query
        required: false
        schema:
          type: string
      - name: isEducation
        in: query
        required: false
        schema:
          type: boolean
      - name: isPersonalized
        in: query
        required: false
        schema:
          type: boolean
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Массив карточек тегов.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/TagSummary'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - limit
        anonymous: true
  /tags/api/Tags/GetPersonalizedTag:
    get:
      operationId: getPersonalizedTag
      summary: Получить персонализированный тег аккаунта
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: accountId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      x-mutates-state: false
      responses:
        '200':
          description: Для проверенной публичной карточки аккаунта вернулся пустой массив. Клиент также обрабатывает
            один объект или null.
          content:
            application/json:
              schema:
                anyOf:
                - type: array
                  items:
                    $ref: '#/components/schemas/TagSummary'
                - $ref: '#/components/schemas/TagSummary'
                - type: 'null'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: 27280.01c3a2a3.chunk.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-live-check:
        status: 200
        media: application/json
        query:
        - accountId
        anonymous: true
  /tags/api/Tags/GetTagsTreeLite:
    get:
      operationId: getTagsTreeLite
      summary: Получить сокращённое дерево категорий тегов
      tags:
      - Теги
      x-evidence: verified
      description: Запрос или ответ проверен на собственной книге или публичном проекте.
      security:
      - {}
      - BearerAuth: []
      parameters:
      - name: onlyCategories
        in: query
        required: false
        schema:
          type: boolean
      - name: status
        in: query
        required: false
        schema:
          type: array
          items:
            type: integer
        style: form
        explode: true
      - name: isHeaderIgnored
        in: query
        required: false
        schema:
          type: boolean
      - name: includeSubCategories
        in: query
        required: false
        schema:
          type: boolean
      - name: limit
        in: query
        required: false
        schema:
          type: integer
      x-mutates-state: false
      responses:
        '200':
          description: Массив сокращённых карточек категорий.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/TagLiteCategory'
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Проверенная форма запроса доступна анонимно. Права для остальных фильтров и данных не
        установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Зафиксирована структура проверенного ответа. Полная схема и ошибки не установлены.
      x-frontend-path: /tags/api/tags/GetTagsTreeLite
      x-live-check:
        status: 200
        media: application/json
        query:
        - onlyCategories
        - status
        - isHeaderIgnored
        - includeSubCategories
        - limit
        anonymous: true
  /tags/api/Tags/RatingsForPeriod:
    get:
      operationId: getTagRatingsForPeriod
      summary: Рейтинги тегов за период
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Клиент подставляет
        page=1 и limit=10 при отсутствии значений. Формат date и диапазоны перечислений отдельно не подтверждены.
      parameters:
      - name: date
        in: query
        required: false
        schema:
          type: string
      - name: type
        in: query
        required: false
        schema:
          type:
          - string
          - integer
      - name: timeIntervalType
        in: query
        required: false
        schema:
          type:
          - string
          - integer
      - name: page
        in: query
        required: false
        schema:
          type: integer
          example: 1
      - name: limit
        in: query
        required: false
        schema:
          type: integer
          example: 10
      x-mutates-state: false
      responses:
        2XX:
          description: Клиент читает JSON. Структура значения не установлена.
          content:
            application/json:
              schema: {}
        '404':
          description: Наблюдавшийся ответ на анонимный запрос с набором параметров из x-live-check. Причина отказа
            и формат тела не установлены.
        default:
          $ref: '#/components/responses/UnknownFailure'
      security:
      - {}
      - BearerAuth: []
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Указаны наблюдавшиеся параметры клиента либо проверенного запроса. Обязательность и
        полный набор фильтров не установлены.
      x-response-coverage: Форма ответа восстановлена по коду клиента. Успешный серверный ответ не подтверждён.
      x-live-check:
        status: 404
        media: application/problem+json
        query:
        - limit
        anonymous: true
  /tags/api/Tags/UpdateCanonical:
    post:
      operationId: updateTagCanonical
      summary: Обновить каноничность и описания тега
      tags:
      - Теги
      x-evidence: frontend
      description: Вызов обнаружен в клиенте редактора. Серверный контракт или эффект не проверен. Редактор указывает
        один и тот же tagId в query и JSON. Допустимые значения canonicalType и descriptionType полностью не установлены.
      parameters:
      - name: tagId
        in: query
        required: false
        schema:
          $ref: '#/components/schemas/OpaqueId'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateTagCanonicalRequest'
      x-mutates-state: true
      responses:
        '200':
          description: Формат успешного ответа не установлен.
        default:
          $ref: '#/components/responses/UnknownFailure'
      x-access-coverage: Гостевой доступ и права по ролям полностью не установлены.
      x-source: main.e7b316c4.js
      x-request-coverage: Клиент отправляет указанные поля. Минимальный набор и серверная обязательность не проверялись.
      x-response-coverage: Формат полезной нагрузки успешного ответа не установлен.
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
  responses:
    UnknownFailure:
      description: Ошибочный ответ. Наблюдались пустое тело, текст и HTML. Единой JSON-схемы ошибки не установлено.
  schemas:
    OpaqueId:
      type: string
      pattern: ^[A-Za-z0-9][A-Za-z0-9_-]*$
      description: Непрозрачный ID. Для пользователя, проекта и блока на практике встречается hex UUID. Теги могут
        иметь другой алфавит.
    ProjectId:
      type: string
      pattern: ^(?:[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})$
      description: Форма ID проекта, принимаемая локальным клиентом.
    LocalizedName:
      type: object
      additionalProperties: true
      properties:
        lang:
          type: string
        name:
          type: string
      required:
      - lang
      - name
    Title:
      oneOf:
      - type: string
      - type: array
        items:
          $ref: '#/components/schemas/LocalizedName'
      description: Карточка обычно возвращает массив локализаций. Некоторые представления клиент читает как строку.
    AdditionalInfoEntry:
      type: object
      additionalProperties: true
      properties:
        name:
          type: string
        value:
          type: string
      required:
      - name
      - value
    CaptionSlot:
      type: object
      additionalProperties: true
      properties:
        text:
          type: string
        visible:
          type: boolean
    CaptionPosition:
      type: object
      additionalProperties: true
      description: Декодированное значение additionalInfo[name=captionPosition]. В Post передаётся строка JSON.
      properties:
        top:
          $ref: '#/components/schemas/CaptionSlot'
        bottom:
          $ref: '#/components/schemas/CaptionSlot'
    MediaFile:
      type: object
      additionalProperties: true
      description: Элемент обработанных файлов. На живых данных originalFileId часто null, а URL относительный.
      properties:
        fileId:
          $ref: '#/components/schemas/OpaqueId'
        containerId:
          $ref: '#/components/schemas/OpaqueId'
        type:
          type: string
        url:
          type: string
        size:
          type: string
        localization:
          type: string
        width:
          type: integer
        height:
          type: integer
        isDeleted:
          type: boolean
        isNew:
          type: boolean
        inProgress:
          type: boolean
        orientaion:
          type: boolean
        isOptimized:
          type: boolean
        crop: {}
        maskNumber: {}
        ratio:
          type: number
        originalFileId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - type: 'null'
    NewAttachmentFile:
      type: object
      additionalProperties: true
      properties:
        fileId:
          $ref: '#/components/schemas/OpaqueId'
        containerId:
          type: string
          example: string
        isNew:
          type: boolean
          example: true
        type:
          type: string
        url:
          type: string
        size:
          type: string
        localization:
          type: string
      required:
      - fileId
      - type
    Attachment:
      type: object
      additionalProperties: true
      properties:
        fileContainerId:
          $ref: '#/components/schemas/OpaqueId'
        postAttachmentId:
          type: string
        referenceId:
          type: string
        text:
          type: string
        description:
          type: string
        type:
          type: integer
        isDeleted:
          type: boolean
        texts: {}
        descriptions: {}
        alt: {}
        originalImageInfo: {}
        textPosition: {}
        position: {}
        scale: {}
        layer: {}
        additionalInfo: {}
        file:
          anyOf:
          - $ref: '#/components/schemas/NewAttachmentFile'
          - type: 'null'
        files:
          type: array
          items:
            $ref: '#/components/schemas/MediaFile'
    Project:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/ProjectId'
        authorId:
          $ref: '#/components/schemas/OpaqueId'
        creatorId:
          $ref: '#/components/schemas/OpaqueId'
        longreadId:
          $ref: '#/components/schemas/OpaqueId'
        titleImageContainerId:
          $ref: '#/components/schemas/OpaqueId'
        bookId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - const: ''
          - type: 'null'
        longreadId_en:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - type: 'null'
        bookChapterNumber:
          anyOf:
          - type: integer
          - type: 'null'
        title:
          $ref: '#/components/schemas/Title'
        status:
          type: integer
          description: 0 — черновик, 1 — опубликован в проверенных карточках. Полный набор значений не установлен.
        tagsID:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        coAuthorIds:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        curatorsIdList:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        titleImages:
          type: array
          items:
            $ref: '#/components/schemas/MediaFile'
        titleImages_en:
          type: array
          items:
            $ref: '#/components/schemas/MediaFile'
        projectType:
          anyOf:
          - type: string
          - type: 'null'
        created:
          type: string
        edited:
          type: string
        published:
          type: string
        friendlyURLPath:
          type: string
        appContext:
          type: string
        appService:
          type: string
        protectedStatus:
          type: integer
        paymentType:
          type: integer
        isProtected:
          type: boolean
        isBook:
          type: boolean
        isBookPublished:
          type: boolean
        isBilingual:
          type: boolean
        isTitleHidden:
          type: boolean
        isProjectInfoHidden:
          type: boolean
        additionalInfo: {}
        author: {}
        creator: {}
        coAuthors: {}
        tags: {}
        childEntities: {}
        longread: {}
        book: {}
    Book:
      type: object
      additionalProperties: true
      description: Книга в редакторе и поле book карточки могут иметь разную полноту. При записи перечитай объект
        нужным методом.
      properties:
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        title:
          $ref: '#/components/schemas/Title'
        status:
          type: integer
        bookType:
          anyOf:
          - type: integer
          - type: 'null'
        tagsID:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        tagIds:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        coAuthorIds:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        bibliographyLink:
          anyOf:
          - type: string
          - type: 'null'
        published:
          type: string
        isProtected:
          type: boolean
        publisher: {}
        chapters: {}
    Post:
      type: object
      additionalProperties: true
      description: Перечитывай и отправляй целиком при обновлении. style сохраняется как строка, даже если его
        не поддерживает MCP.
      properties:
        postId:
          $ref: '#/components/schemas/OpaqueId'
        longreadId:
          $ref: '#/components/schemas/OpaqueId'
        userId:
          $ref: '#/components/schemas/OpaqueId'
        style:
          type: string
        text:
          type: string
        title:
          type: string
        titlePosition:
          type: string
        caption:
          type: string
        color:
          type: string
        localization:
          type: string
        anchorText:
          type: string
        dateCreate:
          type: string
        dateLastChange:
          type: string
        marginTop:
          type: string
        position:
          type: integer
        page:
          type: integer
        positionOnPage:
          type: integer
        like:
          type: integer
        protectedStatus:
          type: integer
        isFirstLetter:
          type: boolean
        isProtected:
          type: boolean
        isAttachmentLiked:
          type: boolean
        loadAdditionalImage:
          type: boolean
        cardId: {}
        cardIds: {}
        contentLangs: {}
        specBlock: {}
        buttons: {}
        projectIds: {}
        contexts: {}
        services: {}
        useRating: {}
        ratings: {}
        isRibbon: {}
        linkText: {}
        additionalInfo:
          type: array
          items:
            $ref: '#/components/schemas/AdditionalInfoEntry'
        attachments:
          type: array
          items:
            $ref: '#/components/schemas/Attachment'
    NewPost:
      allOf:
      - $ref: '#/components/schemas/Post'
      - type: object
        additionalProperties: true
        properties:
          postId:
            const: string
        required:
        - postId
        - longreadId
        - userId
        - style
        - position
    UpdatedPost:
      allOf:
      - $ref: '#/components/schemas/Post'
      - type: object
        additionalProperties: true
        required:
        - postId
        - longreadId
        - userId
    PostKey:
      type: object
      additionalProperties: true
      properties:
        postId:
          $ref: '#/components/schemas/OpaqueId'
      required:
      - postId
    PositionChange:
      type: object
      additionalProperties: true
      properties:
        postId:
          $ref: '#/components/schemas/OpaqueId'
        newPosition:
          type: integer
      required:
      - postId
      - newPosition
    MovePostRequest:
      type: object
      additionalProperties: true
      properties:
        postId:
          $ref: '#/components/schemas/OpaqueId'
        fromLongreadId:
          $ref: '#/components/schemas/OpaqueId'
        toLongreadId:
          $ref: '#/components/schemas/OpaqueId'
        position:
          type: integer
      required:
      - postId
      - fromLongreadId
      - toLongreadId
      - position
    Membership:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        bookChapterNumber:
          type: integer
          minimum: 0
      required:
      - projectId
      - bookId
      - bookChapterNumber
    CreateProject:
      type: object
      additionalProperties: true
      properties:
        authorId:
          $ref: '#/components/schemas/OpaqueId'
        seasonId:
          type: string
        competitionId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - type: 'null'
        status:
          const: 0
        title:
          type: array
          items:
            $ref: '#/components/schemas/LocalizedName'
        tagsID:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
      required:
      - authorId
      - status
      - title
    CreateBook:
      type: object
      additionalProperties: true
      description: Обнаружено в редакторе. Значение bookType определяется режимом интерфейса.
      properties:
        title:
          $ref: '#/components/schemas/Title'
        status:
          const: 0
        bookType:
          type: integer
      required:
      - title
      - status
      - bookType
    BookStatus:
      type: object
      additionalProperties: true
      properties:
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        bookStatus:
          type: integer
      required:
      - bookId
      - bookStatus
    BookAvailability:
      type: object
      additionalProperties: true
      properties:
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        isPrivate:
          type: boolean
      required:
      - bookId
      - isPrivate
    TagUpdate:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        tagsToChange:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
      required:
      - projectId
      - tagsToChange
    CoverUpload:
      type: object
      additionalProperties: true
      properties:
        profileId:
          $ref: '#/components/schemas/OpaqueId'
        fileId:
          $ref: '#/components/schemas/OpaqueId'
        service:
          const: geography
        entityType:
          const: projectimage
      required:
      - profileId
      - fileId
      - service
      - entityType
    PrintPdfRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        orientation:
          type: boolean
          example: true
        size:
          type: string
          example: A4
        localization:
          type: string
          example: Ru
        isPresentation:
          type: boolean
          example: false
        isOutsideTextPosition:
          type: boolean
          example: false
        typeOfRequest:
          type: string
      required:
      - projectId
      - orientation
      - size
      - localization
    Paging:
      type: object
      additionalProperties: true
      properties:
        page:
          type: integer
        pages:
          type: integer
        count:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    ProjectPage:
      type: object
      additionalProperties: true
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/Project'
        paging:
          $ref: '#/components/schemas/Paging'
    Tag:
      type: object
      additionalProperties: true
      properties:
        tagId:
          $ref: '#/components/schemas/OpaqueId'
        name:
          $ref: '#/components/schemas/Title'
        title:
          $ref: '#/components/schemas/Title'
        entityTypes:
          type: array
          items:
            type: string
        additionalTags:
          type: array
          items:
            $ref: '#/components/schemas/Tag'
    UserInfo:
      type: object
      additionalProperties: true
      properties:
        account_id:
          $ref: '#/components/schemas/OpaqueId'
        sub:
          type: string
    AcceptedPdfJobs:
      type: array
      items:
        description: Формат элементов и успешный ответ на этой книге не сверены.
    UnknownObject:
      type: object
      additionalProperties: true
      description: Структура полезной нагрузки не установлена. Нельзя считать эту схему минимально достаточным
        запросом.
    ProjectSummary:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        title:
          $ref: '#/components/schemas/Title'
        status:
          type: integer
        bookId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - const: ''
          - type: 'null'
        longreadId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - type: 'null'
      required:
      - projectId
    ProjectSummaryPage:
      type: object
      additionalProperties: true
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/ProjectSummary'
        paging:
          $ref: '#/components/schemas/Paging'
      required:
      - data
      - paging
    TagSummary:
      type: object
      additionalProperties: true
      properties:
        tagId:
          $ref: '#/components/schemas/OpaqueId'
        title:
          anyOf:
          - type: string
          - type: 'null'
        name:
          anyOf:
          - type: array
            items:
              $ref: '#/components/schemas/LocalizedName'
          - type: 'null'
      required:
      - tagId
    TagListPage:
      type: object
      additionalProperties: true
      properties:
        count:
          type: integer
        data:
          type: array
          items:
            $ref: '#/components/schemas/TagSummary'
      required:
      - count
      - data
    TagLiteCategory:
      type: object
      additionalProperties: true
      properties:
        tagId:
          $ref: '#/components/schemas/OpaqueId'
        name:
          anyOf:
          - type: array
            items:
              $ref: '#/components/schemas/LocalizedName'
          - type: 'null'
        title:
          anyOf:
          - type: string
          - type: 'null'
        position:
          type: integer
        countTags:
          type: integer
        isTranslate:
          type: boolean
        point: {}
        tags: {}
        entityTypes: {}
      required:
      - tagId
    ProjectCropRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        crop:
          type: object
          additionalProperties: true
          properties:
            x:
              type: number
            y:
              type: number
            width:
              type: number
            height:
              type: number
            heigth:
              type: number
            library:
              type: string
              example: brg/crop@1
          required:
          - x
          - y
          - width
          - height
          - heigth
          - library
      required:
      - projectId
      - crop
    ProjectMainPageListFilter:
      type: object
      additionalProperties: true
      properties:
        offset:
          type: integer
        limit:
          type: integer
        sort:
          type:
          - string
          - integer
        tagIds:
          type: array
          items:
            $ref: '#/components/schemas/OpaqueId'
        hasProductCards:
          type: boolean
        onlyBooks:
          type: boolean
        isLite:
          type: boolean
    WithdrawProjectCompetitionRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        competitionId:
          $ref: '#/components/schemas/OpaqueId'
      required:
      - projectId
      - competitionId
    ProjectKeyRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
      required:
      - projectId
    ProjectContextsRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        contexts:
          type: array
          items:
            type: object
            additionalProperties: true
            properties:
              context:
                type: string
              operation:
                type: integer
                enum:
                - 0
                - 1
            required:
            - context
            - operation
      required:
      - projectId
      - contexts
    ProjectProtectionRequest:
      type: object
      additionalProperties: true
      properties:
        projectId:
          $ref: '#/components/schemas/OpaqueId'
        action:
          type: integer
          enum:
          - 0
          - 1
          description: 0 — включить, 1 — выключить по перечислению редактора.
      required:
      - projectId
      - action
    BookCardsRequest:
      type: object
      additionalProperties: true
      properties:
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        cards:
          type: array
          items:
            type: object
            additionalProperties: true
            properties:
              cardId:
                $ref: '#/components/schemas/OpaqueId'
              operation:
                type: integer
                enum:
                - 0
                - 1
                description: 0 — добавить, 1 — убрать в вызовах клиента.
            required:
            - cardId
            - operation
      required:
      - bookId
      - cards
    BookPaymentTypeRequest:
      type: object
      additionalProperties: true
      properties:
        bookId:
          $ref: '#/components/schemas/OpaqueId'
        paymentType:
          type: integer
          enum:
          - 0
          - 1
          description: 0 — Free, 1 — PayBook по перечислению редактора.
      required:
      - bookId
      - paymentType
    PostFromCardRequest:
      type: object
      additionalProperties: true
      properties:
        cardId:
          $ref: '#/components/schemas/OpaqueId'
        longreadId:
          $ref: '#/components/schemas/OpaqueId'
        postId:
          type: string
        position:
          type: integer
      required:
      - cardId
      - longreadId
      - position
    PostProtectionRequest:
      type: object
      additionalProperties: true
      properties:
        postId:
          $ref: '#/components/schemas/OpaqueId'
        action:
          type: integer
          enum:
          - 0
          - 1
          description: 0 — включить, 1 — выключить по перечислению редактора.
      required:
      - postId
      - action
    LongreadProductsRequest:
      type: object
      additionalProperties: true
      properties:
        longreadId:
          $ref: '#/components/schemas/OpaqueId'
        cards:
          type: array
          items:
            type: object
            additionalProperties: true
            properties:
              cardId:
                $ref: '#/components/schemas/OpaqueId'
              operation:
                type: integer
                enum:
                - 0
                - 1
                description: 0 — добавить, 1 — убрать в вызовах клиента.
            required:
            - cardId
            - operation
      required:
      - longreadId
      - cards
    TagPoint:
      type: object
      additionalProperties: true
      properties:
        name:
          type: array
          items:
            $ref: '#/components/schemas/LocalizedName'
        city: {}
        country: {}
        latitude:
          type: number
        longitude:
          type: number
    AddTagRequest:
      type: object
      additionalProperties: true
      properties:
        name:
          type: array
          items:
            $ref: '#/components/schemas/LocalizedName'
        groupId:
          $ref: '#/components/schemas/OpaqueId'
        entityTypes:
          type: array
          items:
            type: string
        level:
          type: integer
        point:
          $ref: '#/components/schemas/TagPoint'
    UpdateTagRequest:
      type: object
      additionalProperties: true
      properties:
        tagId:
          $ref: '#/components/schemas/OpaqueId'
        name:
          type: array
          items:
            $ref: '#/components/schemas/LocalizedName'
        description:
          type: array
          items:
            $ref: '#/components/schemas/LocalizedName'
        point:
          anyOf:
          - $ref: '#/components/schemas/TagPoint'
          - type: 'null'
        images:
          type: array
          items:
            $ref: '#/components/schemas/MediaFile'
        imageContainerId:
          anyOf:
          - $ref: '#/components/schemas/OpaqueId'
          - type: 'null'
        isPersonalized:
          type: boolean
        personalzedAccountId:
          $ref: '#/components/schemas/OpaqueId'
    UpdateTagCanonicalRequest:
      type: object
      additionalProperties: true
      properties:
        tagId:
          $ref: '#/components/schemas/OpaqueId'
        canonicalInfo:
          type: object
          additionalProperties: true
          properties:
            isCanonical:
              type: boolean
            contextInfos:
              type: array
              items:
                type: object
                additionalProperties: true
                properties:
                  domain:
                    type: string
                  canonicalType:
                    type: integer
                    example: 0
        descriptions:
          type: array
          items:
            type: object
            additionalProperties: true
            properties:
              descriptionType:
                type: integer
              position:
                type: integer
                example: 0
              description:
                type: array
                items:
                  $ref: '#/components/schemas/LocalizedName'
              dateCreate:
                type: string
                format: date-time
              dateUpdate:
                type: string
                format: date-time
              contextId:
                $ref: '#/components/schemas/OpaqueId'
              contexts:
                type: array
                items: {}
      required:
      - tagId
      - canonicalInfo
      - descriptions
```
