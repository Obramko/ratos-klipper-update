# Оновлення принтера

[English](UPGRADE.md) · **Українська**

Зі стокового RatOS 2.1.3 (Klipper v0.12.0-402-g2817b348) на RatOS 2.1.3 з Klipper v0.14.0, нашою збіркою конфігуратора і нашим Fluidd. **Поки що так оновлено один принтер**, і його [тести](docs/STATUS.md) ще не закінчено. Решту перевірено офлайн: скрипти оновлення в контейнері, рухи в пакетному режимі Klipper. Що після цього лишається невідомим, описано в [RISKS.md](RISKS.md) (англійською).

Зроби все за один раз, без перерв: після кроку 4 принтер не працюватиме, доки не закінчиш крок 6. Не починай, якщо треба щось терміново надрукувати. Як повернутися з будь-якого кроку, написано в [ROLLBACK.uk.md](ROLLBACK.uk.md).

Команди виконуй через SSH під користувачем `pi`. Твій printer.cfg і макроси лишаються без змін.

## 1. Перевір, з чого починаєш

```bash
git -C ~/klipper rev-parse HEAD && git -C ~/klipper status --short --untracked-files=no
```

Має бути `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da` і більше нічого. Якщо нижче є список файлів, міграція відмовиться працювати: спершу збережи свої зміни.

```bash
git -C ~/ratos-configurator rev-parse HEAD && git -C ~/ratos-configurator branch --show-current && git -C ~/ratos-configurator status --short --untracked-files=no
```

Має бути `20e582a9ff84c31bafd2f1db2f1b9921be7e6f57`, `v2.1.x-deployment-2` і жодного файлу. **Якщо коміт інший, зупинись:** RatOS оновився після того, як зробили цей порт, і порт спершу треба перезібрати під нову версію (див. [кінець сторінки](#подальші-оновлення)).

## 2. Зроби резервну копію

Найнадійніший шлях назад — образ SD-карти. Зроби його, якщо можеш. А це зроби в будь-якому разі:

```bash
mkdir -p ~/before-port && cp -a ~/printer_data/config ~/before-port/ && cp -a ~/printer_data/database ~/before-port/ && git -C ~/beacon rev-parse HEAD > ~/before-port/beacon-commit && ~/klippy-env/bin/pip freeze > ~/before-port/klippy-env.txt && ls ~/before-port
```

Скопіюй `~/before-port` на інший комп'ютер. Там є логіни твого Moonraker, тож нікуди не викладай цю теку.

Beacon зараз **не** оновлюй, навіть якщо Mainsail пропонує. За раз міняємо щось одне.

### Значення shaper у `[input_shaper]`

На цьому принтері їх немає. Якщо в тебе IDEX і в секції `[input_shaper]` файлу `printer.cfg` є `shaper_freq_…` або `shaper_type_…`, зокрема у збереженій частині в кінці, перенеси значення в налаштування `variable_shaper_…` макросів RatOS, а секцію залиш порожньою. Інакше новий Klipper не запуститься.

## 3. Зупини Klipper

Спершу розведи каретки в боки й опусти стіл якнайнижче, а потім:

```bash
sudo systemctl stop klipper
```

## 4. Перемкни конфігуратор на форк

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Obramko/RatOS-configurator.git && git remote set-branches origin v2.1.x-mainline-deployment && git fetch origin v2.1.x-mainline-deployment && git checkout -B v2.1.x-mainline-deployment --track origin/v2.1.x-mainline-deployment
```

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

Для входу через Moonraker конфігуратору потрібен один новий пакет. pnpm 11 і новіші не можуть встановити його пакети, а на 64-бітній системі оновлення RatOS могли поставити саме таку версію, тож команда спершу повертає версію 9.

```bash
sudo systemctl restart ratos-configurator
```

Відкрий конфігуратор у браузері й дочекайся, поки він завантажиться. Якщо в Moonraker увімкнено `force_logins: True`, він візьме твій вхід із Fluidd або попросить увійти. Без цього наступний крок не спрацює.

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

Це власний скрипт оновлення RatOS. Він переводить `~/klipper` на форк і підключає модулі. Останній рядок має повідомити, що оновлення завершилося успішно. Він пише це, навіть якщо модулі не підключилися, тож перевір, що обидва ці файли є і вказують у `~/ratos-configurator`:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

Якщо якогось немає, відкрий конфігуратор у браузері й запусти скрипт ще раз. Потім перевір версію Klipper:

```bash
git -C ~/klipper describe --tags --long && git -C ~/klipper rev-parse HEAD
```

Має бути `v0.14.0-7-g74a002d5` (Git може показати на символ більше) і `74a002d5ceceb0c1e813b3d1e648cb29c364d07b`.

```bash
sudo systemctl restart moonraker
```

## 5. Проший усі плати

Новий Klipper не працює зі старою прошивкою. Сам RatOS у цьому випадку плати не перепрошиє, бо його хук спрацьовує лише після звичайного `git pull`.

Слот SD-карти на Octopus залиш порожнім.

```bash
ratos flash
```

Команда прошиває плати одну за одною. Між прошивками Klipper запускається і показує помилку протоколу, доки не буде прошито всі плати. Так і має бути. «Attempting to recover» — це друга спроба RatOS, ще не помилка.

`ratos flash` повідомляє про успіх, лише якщо є ознака, що прошивка записалася, і плата знову з'явилася. Рядок «The device is there, but there is no sign that the firmware was written» означає, що на платі лишилася стара прошивка або що це не вдалося з'ясувати: проший її ще раз. Перевір, чи повернулися всі три плати, а їхні версії звір у кроці 6:

```bash
ls -l /dev/RatOS/
```

Там мають бути `btt-octopus-11`, `btt-ebb42-12-t0` і `btt-ebb42-12-t1`. Якщо якоїсь немає, подивись, чи не чекає вона в завантажувачі:

```bash
lsusb -d 0483:df11
```

Якщо команда показала пристрій, проший цю плату кнопкою DFU на сторінці обладнання в конфігураторі, по одній платі за раз. Якщо не показала нічого, повтори `ratos flash` один раз, а потім проший плату так, як робив це вперше.

Далі сам Raspberry Pi: для Klipper це четверта плата (`rpi`). На цьому принтері в ньому досі була прошивка з липня 2024 року, тобто попередні оновлення до нього не доходили. Чому, невідомо. Тепер `ratos flash` повідомляє про помилку, якщо прошити його не вдалося. Якщо так сталося або крок 6 показує для `rpi` стару версію, зроби це:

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

У Mainsail на сторінці *Machine* має бути `v0.14.0-7-g…` для `mcu`, `toolboard_t0`, `toolboard_t1` і `rpi`. Перший запуск триває довше, бо Klipper компілює свою допоміжну бібліотеку на C. Плату з іншою версією не прошито: повтори для неї крок 5.

У RatOS Klipper міг падати на старті, коли відкритий Fluidd. У форку це виправлено. Якщо таке все ж станеться, збережи `klippy.log`, закрий Fluidd і перезапусти.

## 7. Встанови наш Fluidd

Це ванільний Fluidd із корисними частинами форку RatOS ([що в ньому є](docs/fluidd-port.md), англійською). Можна зробити це пізніше або не робити зовсім. Moonraker має працювати.

```bash
ratos frontend fluidd
```

Команда спершу зберігає твої налаштування Fluidd у файл і показує, де він. Якщо щось не вдасться, вона поверне стару версію. Якщо браузер після цього досі показує стару версію, натисни RELOAD у повідомленні «New content available». На пораду самої команди двічі перезавантажити сторінку й на рядки від `wget` і `nginx` не зважай.

Щоб перемкнутися пізніше, запусти цю ж команду з `fluidd-vanilla` (офіційний), `fluidd-experimental` (форк RatOS) або `mainsail`. Не роби цього під час друку, бо Moonraker перезапускається ([докладніше](docs/cli-fluidd.md), англійською).

**Поки що не роби хоумінг і не друкуй.** Пройди [TESTPLAN.uk.md](TESTPLAN.uk.md), починаючи з тесту 1.

## Що після цього інакше

- **Хоумінг Z** виводить два рядки `probe at`.
- **Одразу після `G28 X`** припаркована права каретка може обмежувати рух лівої. З твоїм `safe_distance: 55` це нічого не змінює.
- **`QUERY_ENDSTOPS`** показує `stepper_x` замість `x`.
- **`PID_CALIBRATE`** тепер дає менші значення, інколи майже вдвічі, бо в Klipper виправили розрахунок. Твої збережені значення й далі працюють, калібрувати заново не треба.
- **Input shaper** типів EI тепер визначено інакше. Після плану тестів зроби виміри ще раз через `GENERATE_SHAPER_GRAPHS` і впиши значення у `variable_shaper_*`, як і раніше. **Ніколи не вписуй їх у `[input_shaper]`:** на принтері з другою кареткою новий Klipper після цього не запуститься.
- **`PROBE` і `PROBE_ACCURACY`** показують висоту відносно стола, а не відносно зміщення датчика.
- **`LOAD_FILAMENT` і `UNLOAD_FILAMENT`** не працюють у COPY і MIRROR, а відмовляють. Раніше вони крутили обидва екструдери або жодного. Заміна філаменту під час друку в COPY чи MIRROR працює, як раніше, бо пауза вмикає одиночний режим.
- **Конфігуратор** вимагає входу, якщо в Moonraker увімкнено `force_logins: True`, і тепер VAOC та Realtime Analysis із цим працюють.

## Що може зламати порт

- **«Recover» у менеджері оновлень Mainsail** для Klipper, хоч soft, хоч hard. Може повернутися стоковий Klipper. Якщо таке сталося, ще раз запусти `ratos-update.sh` із кроку 4 і перевір коміт.
- **Ручне оновлення Klipper** (`git pull` у `~/klipper`).
- **«Rollback» для Fluidd у менеджері оновлень** одразу після перемикання. Може повернутися версія з іншого репозиторію. Користуйся `ratos frontend`.

## Оновлення Beacon

Версію Beacon не закріплено. Порт перевірено з версією, яка стоїть на твоєму принтері (`7c71e98`), і з найновішою на той момент (`3ccd2e6`). Для кожного наступного оновлення:

1. Запиши поточний коміт: `git -C ~/beacon rev-parse HEAD`.
2. Оновлюй лише Beacon, ніколи не разом із Klipper і ніколи перед друком.
3. Повтори тест 6 із плану тестів від самого початку, тримаючи руку на вимикачі живлення.

## Phase correction

Став плагін лише тоді, коли пройдено весь план тестів разом із друком. Інакше не зрозумієш, яка зі змін спричинила проблему. Прошивати нічого не треба.

```bash
cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh --version v0.17.0
```

Інсталятор запитає пароль для sudo, підключить плагін у `~/klipper/klippy/extras` і додасть запис у `moonraker.conf`. Оновлення RatOS цього підключення не чіпають. Порт перевірено саме з версією v0.17.0. Додай у `printer.cfg`:

```ini
[phase_correction]
steppers: stepper_x, dual_carriage, stepper_y, stepper_y1
accel_chip: adxl345 toolboard_t0
accel_chip_dual_carriage: adxl345 toolboard_t1
calibration_margin: 40
```

```bash
sudo systemctl restart klipper
```

Перед **кожним** калібруванням роби активною ліву голову. Якщо активна права, плагін зупиниться з помилкою `Mode=MIRROR is not supported for carriage=0` ще до початку руху. Виправлення для автора плагіна лежить у [phase-correction/](phase-correction/ISSUE.md).

```gcode
G28
T0
PHASE_CORRECTION_CALIBRATE
```

Плагін сам рухає обидві каретки, зокрема дзеркально по діагоналі для моторів Y. Каретку, яка чекає, він паркує на зовнішньому краї її діапазону. Першого разу тримай руку на вимикачі. Як перевірити й зберегти результат, написано в [інструкції з калібрування плагіна](https://github.com/tetsu97/klipper-phase-correction/blob/main/docs/calibration.md).

## Подальші оновлення

Тепер принтер оновлюється з наших форків, тож нові версії RatOS самі не прийдуть. Щоб узяти нову версію:

1. Впиши нові коміти у [fork.conf](fork.conf).
2. Запусти `./rebuild.sh`. Він зупиниться, якщо якийсь патч більше не накладається або якщо RatOS змінив один із файлів, які ми патчимо.
3. Видали `build/reference`, запусти `tests/run_all.sh` і поясни або виправ кожну відмінність.
4. Опублікуй конфігуратор, як описано в [docs/web-build.md](docs/web-build.md) (англійською). Гілку Klipper запуш із `build/fork/klipper` у її форк, а разом із нею тег релізу Klipper. Без тегу не буде номерів версій, на які посилаються ці інструкції. **Ніколи не видаляй старий коміт Klipper із форка:** принтеру, який ще не оновився, потрібен той коміт, на якому він закріплений. Збережи його тегом.
5. На принтері онови все через Mainsail, як завжди. Якщо коміт Klipper змінився, після цього знову проший усі плати (крок 5).

Новіші за v0.14.0 релізи Klipper потребуватимуть більше роботи: `corexy_stepper_alloc`, на якому тримається кінематика RatOS, у гілці master уже прибрали.
