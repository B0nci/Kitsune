<div align="center">

# Kitsune

**Независимый графический лаунчер для Windows**

**v3.7.0 · Windows x64**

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

## Скриншоты обновления 3.8.6

Предварительный просмотр обновления 3.8.6; скриншоты сделаны на тестовой сборке 3.8.0. Текущий публичный релиз — 3.7.0.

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

Движок включён в полный установщик. Распаковывать ZIP, отдельно устанавливать Python или Zapret не требуется.

**Системные требования:** Windows x64, права администратора.

Для сборки из исходников и переноса установки см. [README_RU.txt](README_RU.txt).

## Авторство

- [bol-van](https://github.com/bol-van/zapret2) — автор оригинального Zapret 2.
- [Flowseal](https://github.com/Flowseal/zapret-discord-youtube) — Windows-сборка, исходные стратегии и базовые списки IP-адресов и доменов.
- [WinDivert](https://github.com/basil00/WinDivert) и [Cygwin](https://cygwin.com/) — компоненты движка.

**[B0nci](https://github.com/B0nci)** — создатель и разработчик Kitsune.

Kitsune — независимый неофициальный проект.

## Лицензия

[MIT](LICENSE) для оригинального кода Kitsune; сторонние компоненты сохраняют собственные лицензии. Подробности: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [FLOWSEAL_NOTICE.txt](FLOWSEAL_NOTICE.txt).

Сведения о проверках и происхождении компонентов: [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

