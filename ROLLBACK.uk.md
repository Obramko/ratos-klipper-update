# ⏪ Повернення на стоковий RatOS

[English](ROLLBACK.md) · **Українська**

> [!NOTE]
> На справжньому принтері цього ще ніхто не робив. Кроки 2 і 3 перевірено в контейнері: конфігуратор RatOS знову запускається, а його скрипт повертає старий Klipper.

**Де ти зупинився?**

| Останнє, що зроблено | Що робити тепер |
|---|---|
| [UPGRADE.uk.md](UPGRADE.uk.md), кроки 1–3 | Нічого ще не змінено: `sudo systemctl start klipper` |
| Крок 4, нічого не прошито | Кроки 2, 3 і 5 нижче. Крок 4 не обов'язковий, але й не зашкодить |
| Крок 5 або пізніший | Кроки 2–5 нижче |
| Встановлено phase correction | Усі кроки нижче, **починаючи з кроку 1** |
| SSH або конфігуратор більше не працює | Запиши назад образ SD-карти, потім крок 4 нижче |

Перед початком розведи каретки в боки й опусти стіл. Команди виконуй через SSH під користувачем `pi`.

## 1. Прибери phase correction, якщо він встановлений

Старий Klipper із ним не запуститься. Видали секцію `[phase_correction]` з `printer.cfg`. Якщо калібрував через `PHASE_CORRECTION_CALIBRATE_LUT`, видали також додані ним рядки: `driver_MSLUT*`, `driver_W*`, `driver_X*` і `driver_START_SIN*`. Потім:

```bash
~/klipper-phase-correction/install.sh -u
```

Якщо він зупиниться з `the printer is busy`, бо Moonraker вимагає входу, переконайся, що нічого не друкується, і зроби так:

```bash
~/klipper-phase-correction/install.sh -u --force
```

```bash
sudo systemctl restart moonraker
```

## 2. Перемкни конфігуратор назад

**Спершу вебінтерфейс,** бо повернути старий уміє лише наша команда `ratos`. Якщо ти не запускав `ratos frontend fluidd`, пропусти це. Для Fluidd від RatOS:

```bash
ratos frontend fluidd-experimental
```

Для Mainsail це `ratos frontend mainsail`. Якщо після цього панель виглядає не так, віднови у Fluidd найновіший `fluidd-settings-….json` у Settings > General. Не користуйся кнопкою Rollback у менеджері оновлень: вона може повернути не ту версію.

**Потім конфігуратор:**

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

✅ Конфігуратор завантажується в браузері. Дочекайся цього, перш ніж іти далі.

> [!NOTE]
> **На 64-бітній системі** наступне оновлення стокового RatOS може зупинити конфігуратор. Це баг RatOS, він трапляється й без нашого форка; [виправляється](docs/web-build.md#the-pnpm-problem) однією командою (англійською). Образ RatOS для Raspberry Pi 32-бітний, його це не зачіпає.

## 3. Дай RatOS повернути свій Klipper

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

🛑 Скрипт відмовляється через локальні зміни? Спершу подивись на них: `git -C ~/klipper status`.

Обидва файли мають бути на місці й вказувати в `~/ratos-configurator`:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

🛑 Якогось немає? Відкрий конфігуратор у браузері й запусти скрипт ще раз.

```bash
git -C ~/klipper rev-parse HEAD
```

✅ `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`, якщо RatOS не випустив нічого новішого.

```bash
sudo systemctl restart moonraker
```

## 4. Проший усі плати старою прошивкою

```bash
ratos flash
```

Перевір плати і, якщо треба, проший Raspberry Pi вручну, як у [кроці 5 з UPGRADE.uk.md](UPGRADE.uk.md#5-проший-усі-плати). Команди ті самі: вони збирають ту версію, яка лежить у `~/klipper`.

## 5. Конфігурація

Оновлення не змінювало `printer.cfg`. Лише якщо на новій версії ти зберіг сітку стола, зміщення чи значення shaper і хочеш повернути старі:

```bash
cp -a ~/printer_data/config/printer.cfg ~/printer_data/config/printer.cfg.port && cp ~/before-port/config/printer.cfg ~/printer_data/config/printer.cfg
```

Так само можна повернути `ratos-variables.cfg`, де зберігаються зміщення VAOC.

```bash
sudo systemctl start klipper
```

✅ На сторінці *Machine* в Mainsail для всіх плат показано `v0.12.0-402-g2817b348`.

Потім зроби хоумінг, тримаючи руку на вимикачі живлення. [Тести 3 і 6](TESTPLAN.uk.md) стануть у пригоді й тут.

## Лише Beacon

Щоб повернутися до версії Beacon, яку ти записав перед оновленням, спершу перевір, чи немає локальних змін:

```bash
git -C ~/beacon status --short --untracked-files=no
```

✅ Команда нічого не вивела? Тоді:

```bash
git -C ~/beacon reset --hard "$(cat ~/before-port/beacon-commit)" && sudo systemctl restart klipper
```

Mainsail знову запропонує оновлення, не встановлюй його. Якщо новіша версія оновила й прошивку самого датчика, ця прошивка лишиться. Повтори [тест 6](TESTPLAN.uk.md#6-хоумінг-z).
