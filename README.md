<div align="center">

<img src="docs/kitsune-logo.png" alt="Логотип Kitsune" width="104">

# Kitsune

**Меньше Лишнего. Больше контроля.**

Лаунчер для Windows x64 на основе Zapret 2

[![3.9.5 Final](https://img.shields.io/badge/3.9.5_Final-pre--release-8957e5)](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5)
[![3.9.0](https://img.shields.io/badge/3.9.0-stable-238636)](https://github.com/B0nci/Kitsune/releases/tag/v3.9.0)
[![MIT](https://img.shields.io/badge/license-MIT-52616b)](LICENSE)

### [Скачать 3.9.5 Final для тестирования · EXE](https://github.com/B0nci/Kitsune/releases/download/v3.9.5/Kitsune_Setup_v3.9.5.exe)

[SHA-256 установщика](https://github.com/B0nci/Kitsune/releases/download/v3.9.5/Kitsune_Setup_v3.9.5.exe.sha256) · [Стабильная 3.9.0](https://github.com/B0nci/Kitsune/releases/tag/v3.9.0) · [Сообщить об ошибке](https://github.com/B0nci/Kitsune/issues/new?template=bug.yml)

[Установка](#установка) · [Окна лаунчера](#окна-лаунчера) · [Мои адреса](#мои-адреса) · [План развития](#план-развития) · [История изменений](CHANGELOG.md)

</div>

Kitsune управляет 24 стратегиями, пользовательскими списками адресов и профилями сервисов. В полный установщик входят лаунчер и собственная сборка winws2 на базе Zapret 2. [Исходные патчи движка](native/README.md)

## Что изменилось после 3.9.0

- **Запуск и остановка.** Статус «Активен» появляется после сигнала готовности ядра. Исправлены ошибки при смене движка, отмене запуска и выходе.
- **Диагностика.** Отчёты сохраняются в фоне. Полный отчёт требует меньше памяти, а «Для отправки» содержит сводку без исходных журналов. Рост журнала движка ограничен.
- **Стратегии.** Выбор остаётся за пользователем. Ручная проверка HTTPS показывает ответ сервера и время запроса. Для оценки видео, голосового чата или игры проверьте сам сервис.
- **Резервные копии.** В расширенной диагностике можно удалить выбранный старый архив. Текущая версия и отдельная копия для отката сохраняются.

## Установка

1. Сохраните настройки и пользовательские списки. При обновлении закройте Kitsune через «Выход» в трее.
2. Скачайте полный установщик из [предварительного релиза 3.9.5](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5). Запустите его с правами администратора. При обновлении используйте прежний каталог.
3. Откройте Kitsune, выберите стратегию и нажмите «Запустить». Дождитесь статуса «Активен» и проверьте нужное приложение.

**Совместимость.** Для 3.9.5 используйте встроенное ядро. Старые внешние сборки без сигнала готовности не смогут подтвердить запуск. Если вы ранее подключали внешний движок, проверьте путь в «Диагностике». [Установка и сборка из исходников](README_RU.txt)

## Окна лаунчера

<details>
<summary>Архивные скриншоты версии 3.8</summary>

<p align="center">
  <a href="docs/screenshots/v3.8/main.webp"><img src="docs/screenshots/v3.8/main.webp" alt="Главное окно — ожидание" width="890"></a>
</p>

| Запуск | Активен |
| :---: | :---: |
| <a href="docs/screenshots/v3.8/main-starting.webp"><img src="docs/screenshots/v3.8/main-starting.webp" alt="Запуск" width="400"></a> | <a href="docs/screenshots/v3.8/main-active.webp"><img src="docs/screenshots/v3.8/main-active.webp" alt="Активен" width="400"></a> |

| Диагностика | Сервисы и диагностика |
| :---: | :---: |
| <a href="docs/screenshots/v3.8/diagnostics.webp"><img src="docs/screenshots/v3.8/diagnostics.webp" alt="Диагностика" width="400"></a> | <a href="docs/screenshots/v3.8/advanced-diagnostics.webp"><img src="docs/screenshots/v3.8/advanced-diagnostics.webp" alt="Сервисы и диагностика" width="400"></a> |

| Настройки | Мои адреса |
| :---: | :---: |
| <a href="docs/screenshots/v3.8/settings.webp"><img src="docs/screenshots/v3.8/settings.webp" alt="Настройки" width="400"></a> | <a href="docs/screenshots/v3.8/my-addresses.webp"><img src="docs/screenshots/v3.8/my-addresses.webp" alt="Мои адреса" width="400"></a> |

| Все адреса | Игровые соединения |
| :---: | :---: |
| <a href="docs/screenshots/v3.8/all-addresses.webp"><img src="docs/screenshots/v3.8/all-addresses.webp" alt="Все адреса" width="400"></a> | <a href="docs/screenshots/v3.8/game-connections.webp"><img src="docs/screenshots/v3.8/game-connections.webp" alt="Игровые соединения" width="400"></a> |

</details>

## Мои адреса

В разделе **Настройки → Мои адреса** выберите «Все стратегии» или одну стратегию. Добавьте домен, URL, IPv4, IPv6 либо подсеть CIDR и нажмите «Сохранить и применить». Для URL правило действует на весь домен. Раздел «Все адреса» позволяет проверить исходные списки, исключения и подсети.

Списки хранятся в `%LOCALAPPDATA%\Kitsune` в файлах `user-rules.txt` и `user-strategy-rules.json`. Они входят в резервную копию настроек. При изменении списка активной стратегии лаунчер перезапускает её. Если запуск завершается ошибкой, Kitsune возвращает прежний список и один раз повторяет запуск.

## Очистка архивов

После нескольких обновлений движка из ZIP в папке установки могут остаться каталоги `.kitsune-engine-archive-…`. Для очистки запустите встроенный движок и после появления статуса «Активен» остановите его. В том же сеансе откройте **Диагностика → Расширенные → Удалить старый архив…**.

Выберите одну папку и проверьте её содержимое перед подтверждением. В архиве могут быть старые списки и настройки. Если корзина Windows недоступна, удаление может оказаться необратимым. «Откат движка» возвращает предыдущую версию движка и её настройки.

## Обратная связь

В [сообщении об ошибке](https://github.com/B0nci/Kitsune/issues/new?template=bug.yml) укажите сборку Windows, версию Kitsune, шаги и результат. В «Диагностике» можно сохранить отчёт «Для отправки». Проверьте его перед публикацией. Полный журнал может содержать IP-адреса, домены и локальные пути. [Безопасность](SECURITY.md)

## План развития

[![Kitsune Roadmap · 3.9.3 — 4.0 New Era](docs/roadmap.png)](docs/roadmap.png)

**3.9.5 Final** проходит публичное тестирование. Отзывы помогут определить приоритеты **4.0 New Era**. [План работ в PDF](docs/roadmap.pdf)

## Авторство

- [bol-van](https://github.com/bol-van/zapret2) — автор оригинального Zapret 2.
- [Flowseal](https://github.com/Flowseal/zapret-discord-youtube) — Windows-сборка, исходные стратегии и базовые списки IP-адресов и доменов.
- [WinDivert](https://github.com/basil00/WinDivert) и [Cygwin](https://cygwin.com/) — компоненты движка.

Автор Kitsune — **[B0nci](https://github.com/B0nci)**.

Kitsune — независимый неофициальный проект.

## Лицензия

На оригинальный код Kitsune распространяется лицензия [MIT](LICENSE). У сторонних компонентов свои условия. [Уведомления о лицензиях](THIRD_PARTY_NOTICES.md) · [Flowseal](FLOWSEAL_NOTICE.txt)

[Проверки перед выпуском](RELEASE_CHECKLIST.md)
