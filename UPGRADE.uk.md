# 🚀 Оновлення принтера

[English](UPGRADE.md) · **Українська**

Зі стокового RatOS 2.1.3 на RatOS 2.1.3 з Klipper v0.14.0, нашим конфігуратором і, якщо захочеш, нашим Fluidd.

> [!WARNING]
> **Поки що так оновлено лише один принтер**, і його [тести](docs/STATUS.md) (англійською) ще не закінчено. Перш ніж починати, прочитай, [що не перевірено](RISKS.uk.md).

| Крок | Чи працює принтер після нього? |
|---|---|
| 1. [Перевір, з чого починаєш](#1-перевір-з-чого-починаєш) | ✅ |
| 2. [Зроби резервну копію](#2-зроби-резервну-копію) | ✅ |
| 3. [Зупини Klipper](#3-зупини-klipper) | ⏸️ доки знову не запустиш |
| 4. [Перемкни конфігуратор на форк](#4-перемкни-конфігуратор-на-форк) | ❌ |
| 5. [Проший усі плати](#5-проший-усі-плати) | ❌ |
| 6. [Запусти й перевір](#6-запусти-й-перевір) | 🧪 готовий до плану тестів |
| 7. [Встанови наш Fluidd](#7-встанови-наш-fluidd) | 🧪 готовий до плану тестів |

- **Зроби все за один раз**, і не тоді, коли треба щось терміново надрукувати: від кроку 4 до кроку 6 принтер не працює.
- **Команди виконуй через SSH** під користувачем `pi`.
- **Твій `printer.cfg` і макроси лишаються як є.** Єдиний виняток описано в кроці 2.
- **Повернутися можна** з будь-якого кроку: [ROLLBACK.uk.md](ROLLBACK.uk.md).

Назви плат і версії нижче — з мого V-Core 4 500 IDEX.

## 1. Перевір, з чого починаєш

```bash
git -C ~/klipper rev-parse HEAD && git -C ~/klipper status --short --untracked-files=no
```

✅ `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da` і нижче нічого.

🛑 Нижче є список файлів? Спершу збережи свої зміни, інакше оновлення відмовиться працювати.

```bash
git -C ~/ratos-configurator rev-parse HEAD && git -C ~/ratos-configurator branch --show-current && git -C ~/ratos-configurator status --short --untracked-files=no
```

✅ `20e582a9ff84c31bafd2f1db2f1b9921be7e6f57`, `v2.1.x-deployment-2` і жодного файлу.

🛑 **Інший коміт? Зупинись.** RatOS відтоді оновився, і цей проєкт спершу треба [перезібрати під нову версію](#подальші-оновлення).

## 2. Зроби резервну копію

Якщо можеш, зроби образ SD-карти: це найнадійніший шлях назад. А цю команду виконай у будь-якому разі:

```bash
mkdir -p ~/before-port && cp -a ~/printer_data/config ~/before-port/ && cp -a ~/printer_data/database ~/before-port/ && git -C ~/beacon rev-parse HEAD > ~/before-port/beacon-commit && ~/klippy-env/bin/pip freeze > ~/before-port/klippy-env.txt && ls ~/before-port
```

Скопіюй `~/before-port` на інший комп'ютер. Там є логіни твого Moonraker, тож нікуди не викладай цю теку.

- **Не оновлюй зараз Beacon**, навіть якщо Mainsail пропонує. За раз міняємо щось одне.
- **IDEX зі значеннями в `[input_shaper]`?** Якщо в `printer.cfg` там є `shaper_freq_…` або `shaper_type_…`, зокрема у збереженій частині в кінці, перенеси їх у налаштування `variable_shaper_…` макросів RatOS, а секцію залиш порожньою. Інакше новий Klipper не запуститься.

## 3. Зупини Klipper

Спершу розведи каретки в боки й опусти стіл якнайнижче.

```bash
sudo systemctl stop klipper
```

## 4. Перемкни конфігуратор на форк

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Obramko/RatOS-configurator.git && git remote set-branches origin v2.1.x-mainline-deployment && git fetch origin v2.1.x-mainline-deployment && git checkout -B v2.1.x-mainline-deployment --track origin/v2.1.x-mainline-deployment
```

Далі пакети. Конфігуратору потрібен один новий, а встановити їх можуть лише pnpm 9 і 10:

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

```bash
sudo systemctl restart ratos-configurator
```

Відкрий конфігуратор у браузері й дочекайся, поки він завантажиться. З `force_logins: True` у Moonraker він візьме твій вхід із Fluidd або попросить увійти. Без цього наступна команда не спрацює.

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

Це власний скрипт оновлення RatOS, він ставить новий Klipper. ✅ Останній рядок повідомляє, що оновлення завершилося успішно. Він пише це, навіть якщо чогось бракує, тож перевір, що обидва файли є і вказують у `~/ratos-configurator`:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

🛑 Якогось немає? Відкрий конфігуратор у браузері й запусти скрипт ще раз. Потім перевір версію:

```bash
git -C ~/klipper describe --tags --long && git -C ~/klipper rev-parse HEAD
```

✅ `v0.14.0-7-g74a002d5` (можливо, на символ довше) і `74a002d5ceceb0c1e813b3d1e648cb29c364d07b`.

```bash
sudo systemctl restart moonraker
```

## 5. Проший усі плати

Новий Klipper не розуміє старої прошивки, а сам RatOS тут плати не прошиє. Слот SD-карти на Octopus залиш порожнім.

```bash
ratos flash
```

Між платами Klipper запускається й показує помилку протоколу. Поки не прошито всі, це нормально. «Attempting to recover» — це друга спроба, а не помилка.

🛑 «The device is there, but there is no sign that the firmware was written»? Проший цю плату ще раз.

Перевір, чи повернулися всі плати:

```bash
ls -l /dev/RatOS/
```

✅ `btt-octopus-11`, `btt-ebb42-12-t0` і `btt-ebb42-12-t1`.

🛑 Якоїсь немає? Подивись, чи не чекає вона в завантажувачі:

```bash
lsusb -d 0483:df11
```

- **Команда показала пристрій:** проший цю плату кнопкою DFU на сторінці обладнання в конфігураторі, по одній платі за раз.
- **Не показала нічого:** повтори `ratos flash` один раз, а потім проший плату так, як робив це вперше.

**Raspberry Pi** теж рахується за плату (`rpi`), і `ratos flash` прошиває і його. Лише якщо це не вдалося або крок 6 показує для `rpi` стару версію, проший його вручну:

```bash
sudo systemctl stop klipper
```

```bash
cp ~/ratos-configurator/configuration/boards/rpi/firmware.config ~/klipper/.config && make -C ~/klipper olddefconfig && make -C ~/klipper clean && make -C ~/klipper
```

```bash
sudo systemctl stop klipper_mcu && sudo make -C ~/klipper flash && sudo chown -R pi:pi ~/klipper && sudo systemctl start klipper_mcu
```

Прошивка Beacon лишається та сама.

## 6. Запусти й перевір

```bash
sudo systemctl start klipper
```

Перший запуск триває довше, бо Klipper компілює одну зі своїх частин.

✅ У Mainsail на сторінці *Machine* показано `v0.14.0-7-g…` для `mcu`, `toolboard_t0`, `toolboard_t1` і `rpi`.

🛑 Інша версія означає, що плату не прошито: повтори для неї крок 5.

🛑 Klipper падає на старті з відкритим Fluidd? У форку це виправлено, тож, будь ласка, збережи `klippy.log`. Потім закрий Fluidd і перезапусти.

## 7. Встанови наш Fluidd

Це необов'язково, і можна зробити пізніше. Це офіційний Fluidd разом із корисними частинами того, що від RatOS ([список](docs/fluidd-port.md), англійською). Moonraker має працювати.

```bash
ratos frontend fluidd
```

- **Твої налаштування** команда спершу збереже у файл і покаже, де він. Якщо щось не вдасться, повернеться стара версія.
- **У браузері досі стара версія?** Натисни RELOAD у повідомленні «New content available». На пораду команди двічі перезавантажити сторінку й на рядки від `wget` і `nginx` не зважай.
- **Інший інтерфейс пізніше:** [USAGE.uk.md](USAGE.uk.md#-інший-вебінтерфейс).

> [!CAUTION]
> **Поки що не роби хоумінг і не друкуй.** Пройди [TESTPLAN.uk.md](TESTPLAN.uk.md), починаючи з тесту 1.

## 🔄 Що після цього інакше

- **Хоумінг Z** виводить два рядки `probe at`.
- **Одразу після `G28 X`** припаркована права каретка може обмежувати ліву. З `safe_distance: 55` нічого не змінюється.
- **`QUERY_ENDSTOPS`** показує `stepper_x` замість `x`.
- **`PID_CALIBRATE`** дає менші значення, інколи майже вдвічі, бо в Klipper виправили розрахунок. Твої збережені значення й далі працюють.
- **Input shaper** типів EI тепер визначено інакше. Після плану тестів зроби виміри ще раз, дивись [тест 12](TESTPLAN.uk.md#12-коли-все-пройдено).
- **`PROBE` і `PROBE_ACCURACY`** показують висоту відносно стола, а не відносно зміщення датчика.
- **`LOAD_FILAMENT` і `UNLOAD_FILAMENT`** відмовляють у COPY і MIRROR. Заміна філаменту під час такого друку працює, як раніше.
- **Конфігуратор** вимагає входу, якщо в Moonraker увімкнено `force_logins: True`. VAOC і Realtime Analysis тепер із цим працюють.

## 🚫 Що може скасувати оновлення

- **«Recover» для Klipper** у менеджері оновлень Mainsail, хоч soft, хоч hard. Може повернутися стоковий Klipper. Якщо таке сталося, ще раз запусти `ratos-update.sh` із кроку 4 і перевір версію.
- **Ручне оновлення Klipper** через `git pull` у `~/klipper`.
- **«Rollback» для Fluidd** у менеджері оновлень одразу після перемикання. Може повернутися не та версія. Користуйся `ratos frontend`.

## 🔮 Потім

### Phase correction

Став цей плагін лише тоді, коли пройдено весь план тестів разом із друком. Інакше не зрозумієш, яка зі змін спричинила проблему. Прошивати нічого не треба.

```bash
cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh --version v0.17.0
```

**Якщо твій Moonraker вимагає входу**, інсталятор не може спитати в нього, чи принтер вільний. Після завантаження він зупиниться з повідомленням `the printer is busy`. Переконайся, що нічого не друкується, і пропусти цю перевірку. Вебпанель плагіна зі входом не працює, тож її теж не став:

```bash
~/klipper-phase-correction/install.sh --version v0.17.0 --force --no-panel
```

```bash
sudo systemctl restart moonraker
```

Інсталятор запитає пароль для sudo й додасть запис у `moonraker.conf`. Ми перевіряли з версією v0.17.0. Додай у `printer.cfg`:

```ini
[phase_correction]
steppers: stepper_x, dual_carriage, stepper_y, stepper_y1
accel_chip: adxl345 toolboard_t0
accel_chip_dual_carriage: adxl345 toolboard_t1
calibration_margin: 40
link_budget: 0
```

`link_budget: 0` потрібен, бо RatOS називає порт плати `/dev/btt-…`. Плагін не бачить, що це USB, вважає його повільним послідовним портом і під час друку робив би поправку грубішою. Якщо твоя плата справді підключена через UART або CAN, цей рядок не додавай.

```bash
sudo systemctl restart klipper
```

Перед **кожним** калібруванням роби активною ліву голову. З правою плагін зупиниться з помилкою `Mode=MIRROR is not supported for carriage=0` ще до початку руху ([виправлення для автора](phase-correction/ISSUE.md), англійською).

```gcode
G28
T0
PHASE_CORRECTION_CALIBRATE
```

🛑 Плагін сам рухає обидві каретки, зокрема назустріч одна одній. Першого разу тримай руку на вимикачі живлення. Як перевірити й зберегти результат, написано в [інструкції плагіна](https://github.com/tetsu97/klipper-phase-correction/blob/main/docs/calibration.md) (англійською).

### Оновлення Beacon

Ми перевіряли з Beacon `7c71e98` і `3ccd2e6`. RatOS не закріплює його версію, тож для кожного наступного оновлення:

1. Запиши поточний коміт: `git -C ~/beacon rev-parse HEAD`.
2. Оновлюй лише Beacon, ніколи не разом із Klipper і ніколи перед друком.
3. Повтори [тест 6](TESTPLAN.uk.md#6-хоумінг-z) від самого початку, тримаючи руку на вимикачі живлення.

### Подальші оновлення

Тепер принтер оновлюється з наших форків, тож новий RatOS прийде лише після того, як хтось їх перезбере. Що для цього треба:

1. Впиши нові коміти у [fork.conf](fork.conf).
2. Запусти `./rebuild.sh`. Він зупиниться, якщо якийсь патч більше не накладається або RatOS змінив один із файлів, які ми патчимо.
3. Видали `build/reference`, запусти `tests/run_all.sh` і поясни або виправ кожну відмінність.
4. Опублікуй конфігуратор, як описано в [docs/web-build.md](docs/web-build.md) (англійською). Гілку Klipper запуш із `build/fork/klipper` разом із тегом релізу Klipper: із нього беруться номери версій, наведені вище. **Ніколи не видаляй старий коміт Klipper із форка**, збережи його тегом. Він іще потрібен принтеру, який не оновився.
5. На принтері онови все через Mainsail, як завжди. Якщо коміт Klipper змінився, знову проший усі плати (крок 5).

Новіші за v0.14.0 релізи Klipper потребуватимуть більше роботи: `corexy_stepper_alloc`, на якому тримається кінематика RatOS, у гілці master уже прибрали.
