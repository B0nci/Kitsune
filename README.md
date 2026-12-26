<div align="center">

<img src="docs/kitsune-logo.png" alt="Логотип Kitsune" width="128">

# Kitsune

**Независимый графический лаунчер для Windows**

[![Версия v3.9.0](https://img.shields.io/badge/версия-v3.9.0-6753a5)](https://github.com/B0nci/Kitsune/releases/tag/v3.9.0)
![Windows x64](https://img.shields.io/badge/Windows-x64-2675bf)
[![Лицензия MIT](https://img.shields.io/badge/лицензия-MIT-437c5b)](LICENSE)

### [Скачать Kitsune v3.9.0 для Windows (.exe)](https://github.com/B0nci/Kitsune/releases/download/v3.9.0/Kitsune_Setup_v3.9.0.exe)

[Последняя версия](https://github.com/B0nci/Kitsune/releases/latest) · [SHA-256](https://github.com/B0nci/Kitsune/releases/download/v3.9.0/Kitsune_Setup_v3.9.0.exe.sha256) · [История изменений](CHANGELOG.md)

[Возможности](#возможности) · [Установка](#установка) · [Скриншоты](#скриншоты) · [Ограничения](#ограничения) · [План развития](#план-развития)

</div>

## О проекте

Kitsune — независимый Windows-лаунчер на основе Zapret 2 с собственным интерфейсом и модифицированной сборкой winws2 ([исходные патчи и сборка](native/README.md)). Он объединяет управление стратегиями, настройку движка и диагностику сетевых соединений.

## Возможности

- Встроенный Kitsune Core на основе winws2 и готовые стратегии.
- Управление стратегиями, избранное, профили сервисов и системный трей.
- Мониторинг состояния ядра, HTTPS-проверки, история и игровая диагностика.
- Автоперезапуск при сбое, резервное копирование, локальное обновление движка и откат.
- Пользовательские адреса: общий список и отдельные списки стратегий, импорт/экспорт TXT, сохранение при обновлении.
- Установщик с выбором каталога и штатным удалением.
- Проверка целостности встроенного движка, полный текстовый отчёт и сокращённый отчёт для отправки.

## Скриншоты

Интерфейс версии 3.8.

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

## Установка

1. Скачайте установщик EXE из [Releases](https://github.com/B0nci/Kitsune/releases/latest).
2. Запустите его и выберите папку установки.
3. Откройте Kitsune и выберите стратегию.

Движок включён в полный установщик. Отдельно устанавливать Python или Zapret не требуется. При обновлении закройте старый лаунчер через трей и используйте прежний путь.

**Системные требования:** Windows x64, права администратора.

Для сборки из исходников и переноса установки см. [README_RU.txt](README_RU.txt).

## Мои адреса (3.8)

Откройте **Настройки → Мои адреса**, выберите «Все стратегии» или нужную стратегию, введите домен, HTTP(S)-ссылку, IPv4/IPv6 или CIDR и нажмите «Сохранить и применить». URL применяется ко всему домену. Поиск показывает совпадения в подключённых файлах движка (включая исключения и подсети); при добавлении уже найденного адреса требуется отдельное подтверждение. «Все адреса» открывает общий просмотр подключённых списков и сохранённых профилей с живым фильтром и постраничным выводом (300 записей). При изменении списка активной стратегии она перезапускается; при ошибке запуска восстанавливается предыдущий список и выполняется одна попытка восстановления. Неактивные стратегии не перезапускаются.

Списки хранятся отдельно в `%LOCALAPPDATA%\Kitsune`: `user-rules.txt` и `user-strategy-rules.json`; исходные списки движка не изменяются. Встроенная резервная копия включает оба файла. Реальная доступность зависит от условий сети и выбранной стратегии.

## Ограничения

Доступность сервисов зависит от сети и выбранной стратегии. Успешная HTTPS-проверка подтверждает результат для проверенного адреса. Доступность игровых соединений проверяйте отдельно.

## План развития

**Меньше лишнего. Больше контроля.**

[![Kitsune Roadmap · 3.9.3 — 4.0 New Era](docs/roadmap.png)](docs/roadmap.png)

- **3.9.3 — Stability.** Проверяем восстановление после сна и сбоев, ограничиваем повторные запуски и проверяем целостность движка.
- **3.9.4 — Performance.** Измеряем расход RAM, нагрузку на CPU и время запуска. Устраняем узкие места по результатам замеров.
- **3.9.5 — Final.** Очищаем старые копии только с согласия пользователя. Сохраняем последнюю рабочую версию, проверяем обновление и откат. После финальных тестов готовим выпуск.
- **4.0 — New Era.** Определим концепцию отдельно по итогам серии 3.9.x и отзывам пользователей.

**Что сохраняем в 3.9.x.** Главное окно, масштабирование DPI, ядро и стратегии остаются без изменений. Не добавляем новые панели, фоновые службы и автоматическое скачивание обновлений.

[План работ и ограничения в PDF](docs/roadmap.pdf) · Планы могут измениться по итогам тестирования.

## Авторство

- [bol-van](https://github.com/bol-van/zapret2) — автор оригинального Zapret 2.
- [Flowseal](https://github.com/Flowseal/zapret-discord-youtube) — Windows-сборка, исходные стратегии и базовые списки IP-адресов и доменов.
- [WinDivert](https://github.com/basil00/WinDivert) и [Cygwin](https://cygwin.com/) — компоненты движка.

**[B0nci](https://github.com/B0nci)** — создатель и разработчик Kitsune.

Kitsune — независимый неофициальный проект.

## Лицензия

[MIT](LICENSE) для оригинального кода Kitsune; сторонние компоненты сохраняют собственные лицензии. Подробности: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [FLOWSEAL_NOTICE.txt](FLOWSEAL_NOTICE.txt).

Сведения о проверках и происхождении компонентов: [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).
