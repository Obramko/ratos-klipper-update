# Повернення на стоковий RatOS

[English](ROLLBACK.md) · **Українська**

На справжньому принтері не перевірено. Кроки 2 і 3 перевірено в контейнері: конфігуратор RatOS знову запускається, а його скрипт повертає форк на закріплений у RatOS коміт.

**Де ти зупинився?**

| Останнє, що зроблено | Що робити |
|---|---|
| Кроки 1–3 з [UPGRADE.uk.md](UPGRADE.uk.md) | Нічого ще не змінено: `sudo systemctl start klipper` |
| Крок 4 (конфігуратор перемкнено), нічого не прошито | Кроки 2, 3 і 5 нижче. Прошивати (крок 4) не обов'язково, але й не зашкодить |
| Крок 5 або пізніший | Усі кроки нижче |
| Встановлено phase correction | Усі кроки нижче, **починаючи з кроку 1** |
| SSH або конфігуратор більше не працює | Запиши назад образ SD-карти, потім крок 4 нижче |

Перед початком розведи каретки в боки й опусти стіл. Команди виконуй через SSH під користувачем `pi`.

## 1. Прибери phase correction, якщо він встановлений

Старий Klipper із ним не запуститься. Видали секцію `[phase_correction]` з `printer.cfg`. Якщо калібрував через `PHASE_CORRECTION_CALIBRATE_LUT`, видали також додані ним рядки `driver_MSLUT*`, `driver_W*`, `driver_X*` і `driver_START_SIN*`. Потім:

```bash
~/klipper-phase-correction/install.sh -u
```

## 2. Перемкни конфігуратор назад

Спершу поверни той вебінтерфейс, який був. Це вміє лише наша команда `ratos`, тож зроби це до всього іншого. Fluidd від RatOS:

```bash
ratos frontend fluidd-experimental
```

Якщо в тебе був Mainsail, запусти натомість `ratos frontend mainsail`. Якщо ти не запускав `ratos frontend fluidd`, пропусти це. Якщо після цього панель виглядає не так, віднови у Fluidd найновіший `fluidd-settings-….json` у Settings > General. Не користуйся для цього кнопкою Rollback у менеджері оновлень: вона може повернути не ту версію.

```bash
sudo systemctl stop klipper
```

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Rat-OS/RatOS-configurator.git && git remote set-branches origin '*' && git fetch origin && git checkout v2.1.x-deployment-2
```

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

```bash
sudo systemctl restart ratos-configurator
```

Дочекайся, поки конфігуратор завантажиться в браузері.

**Пізніше, вже на стоковому RatOS і 64-бітній системі:** його наступне оновлення поставить найновіший pnpm, і конфігуратор перестане запускатися. Це баг RatOS, він трапляється й без порту. Образ RatOS для Raspberry Pi 32-бітний, його це не зачіпає. [Виправляється](docs/web-build.md#the-pnpm-problem) однією командою (англійською).

## 3. Дай RatOS повернути свій Klipper

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

Обидва ці файли мають бути на місці й вказувати в `~/ratos-configurator`. Якщо якогось немає, відкрий конфігуратор у браузері й запусти скрипт ще раз:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

```bash
git -C ~/klipper rev-parse HEAD
```

Має бути `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`, якщо RatOS не випустив нічого новішого. Якщо скрипт відмовляється через локальні зміни, спершу подивись на них: `git -C ~/klipper status`.

```bash
sudo systemctl restart moonraker
```

## 4. Проший усі плати старою прошивкою

```bash
ratos flash
```

Далі сам Raspberry Pi, як у кроці 5 з [UPGRADE.uk.md](UPGRADE.uk.md#5-проший-усі-плати). Команди ті самі: вони збирають ту версію, яка лежить у `~/klipper`.

## 5. Конфігурація

Порт не змінював `printer.cfg`. Якщо на новій версії ти зберіг сітку стола, зміщення чи значення shaper і хочеш повернути старі:

```bash
cp -a ~/printer_data/config/printer.cfg ~/printer_data/config/printer.cfg.port && cp ~/before-port/config/printer.cfg ~/printer_data/config/printer.cfg
```

Так само можна повернути `ratos-variables.cfg`, де зберігаються зміщення VAOC.

```bash
sudo systemctl start klipper
```

Перевір, що на сторінці *Machine* в Mainsail для всіх плат показано `v0.12.0-402-g2817b348`. Потім зроби хоумінг, тримаючи руку на вимикачі живлення: тести 3 і 6 з [TESTPLAN.uk.md](TESTPLAN.uk.md) стануть у пригоді й тут.

## Лише Beacon

Щоб повернутися до версії Beacon, яку ти записав перед оновленням:

```bash
git -C ~/beacon status --short --untracked-files=no
```

Якщо команда нічого не вивела:

```bash
git -C ~/beacon reset --hard "$(cat ~/before-port/beacon-commit)" && sudo systemctl restart klipper
```

Mainsail знову запропонує оновлення, не встановлюй його. Якщо новіша версія встигла оновити й прошивку самого датчика, ця прошивка лишиться. Повтори тест 6 із плану тестів.
