<div align="center">

# Kitsune

**Независимый графический лаунчер для Windows**

[Русский](#о-проекте) · [English](#english)

**v3.7.0 · Windows x64 · Private release**

### [⬇ Скачать Kitsune (.exe)](https://github.com/B0nci/Kitsune/releases/download/v3.7.0/Kitsune_Setup_v3.7.0.exe)

[Последняя версия](https://github.com/B0nci/Kitsune/releases/latest) · [SHA-256](https://github.com/B0nci/Kitsune/releases/download/v3.7.0/Kitsune_Setup_v3.7.0.exe.sha256) · [История изменений](CHANGELOG.md)

</div>

## О проекте

Kitsune — независимый Windows-лаунчер на основе Zapret 2 с собственным интерфейсом и форком ядра winws2. Он объединяет управление стратегиями, настройку движка и диагностику сетевых соединений.

## Возможности

- Встроенный Kitsune Core на основе winws2 и готовые стратегии.
- Управление стратегиями, избранное, профили сервисов и системный трей.
- Мониторинг состояния ядра, HTTPS-проверки, история и игровая диагностика.
- Автоперезапуск при сбое, резервное копирование, локальное обновление движка и откат.
- Установщик с выбором каталога и штатным удалением.

HTTPS-проверка не гарантирует доступность всех сервисов и игровых серверов.

## Скриншоты / Screenshots

![Главное окно / Main window](docs/screenshots/main.webp)

| Стратегии / Strategies | Сервисы и диагностика / Services and diagnostics |
| --- | --- |
| ![Стратегии](docs/screenshots/strategies.webp) | ![Диагностика](docs/screenshots/diagnostics.webp) |

## Установка

1. Скачайте установщик EXE из [Releases](https://github.com/B0nci/Kitsune/releases/latest).
2. Запустите его и выберите папку установки.
3. Откройте Kitsune и выберите стратегию.

Движок включён в полный установщик. Распаковывать ZIP, отдельно устанавливать Python или Zapret не требуется.

**Системные требования:** Windows x64, права администратора. Доступ к скачиванию предоставляется участникам приватного репозитория.

Для сборки из исходников и переноса установки см. [README_RU.txt](README_RU.txt).

## Авторство

- [bol-van](https://github.com/bol-van/zapret2) — автор оригинального Zapret 2.
- [Flowseal](https://github.com/Flowseal/zapret-discord-youtube) — Windows-сборка, исходные стратегии и базовые списки IP-адресов и доменов.
- [WinDivert](https://github.com/basil00/WinDivert) и [Cygwin](https://cygwin.com/) — компоненты движка.

**[B0nci](https://github.com/B0nci)** — создатель и разработчик Kitsune.

Kitsune — независимый неофициальный проект.

## Лицензия

[MIT](LICENSE) для оригинального кода Kitsune; сторонние компоненты сохраняют собственные лицензии. Подробности: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [FLOWSEAL_NOTICE.txt](FLOWSEAL_NOTICE.txt).

Публичное распространение требует завершения [лицензионной проверки](RELEASE_CHECKLIST.md).

## English

Kitsune is an independent Windows GUI launcher based on Zapret 2 with a custom winws2 fork, strategy management, service profiles, diagnostics, backup and rollback.

**[Download the Windows x64 installer](https://github.com/B0nci/Kitsune/releases/latest)** (private repository access required). The full installer includes the engine; Python and separate engine installation are not required.

Original engine: [bol-van](https://github.com/bol-van/zapret2). Windows distribution, presets and base IP/domain lists: [Flowseal](https://github.com/Flowseal/zapret-discord-youtube).

**[B0nci](https://github.com/B0nci)** — creator and developer of Kitsune.

See [LICENSE](LICENSE), [third-party notices](THIRD_PARTY_NOTICES.md) and [release checklist](RELEASE_CHECKLIST.md). Public redistribution has not been approved.
