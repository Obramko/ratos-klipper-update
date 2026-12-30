# 🧭 Як користуватися новими функціями

[English](USAGE.md) · **Українська**

Тут описано, що цей проєкт додає до RatOS і як цим користуватися. Усе інше працює так само, як у RatOS. Ще не оновив принтер? Почни з [UPGRADE.uk.md](UPGRADE.uk.md).

| Функція | Що треба зробити |
|---|---|
| 🧵 [Spoolman із двома головами](#-spoolman-із-двома-головами) | Скопіювати макроси в `printer.cfg`, додати секцію в `moonraker.conf` |
| 🪝 [Власний G-code під час зміни голови](#-власний-g-code-під-час-зміни-голови) | Написати макрос |
| 👥 [IDEX у Fluidd](#-idex-у-fluidd) | Встановити наш Fluidd |
| 💻 [Інший вебінтерфейс](#-інший-вебінтерфейс) | Одна команда |
| 🔑 [VAOC і Realtime Analysis із входом](#-vaoc-і-realtime-analysis-із-входом) | Нічого |

## 🧵 Spoolman із двома головами

Кожна голова має свою котушку, і зміна голови перемикає на неї. У режимах copy та mirror філамент списується з обох котушок.

> [!NOTE]
> Ця й наступна функції з'явилися у збірці від 30 грудня 2026 року. Якщо форк у тебе стоїть з давнішого часу, спершу онови конфігуратор і Fluidd. На принтері поки перевірено лише перемикання котушки разом із головою, решту — тільки офлайн.

Потрібна робоча секція `[spoolman]` у `moonraker.conf` ([інструкція Moonraker](https://moonraker.readthedocs.io/en/latest/configuration/#spoolman), англійською).

1. **Скопіюй це в `printer.cfg`**, нижче `[include RatOS.cfg]`. Якщо якісь із цих макросів у тебе вже є, наприклад з інструкції Fluidd, старі прибери.

```ini
# Spoolman with two toolheads
[gcode_macro T0]
variable_spool_id: None

[gcode_macro T1]
variable_spool_id: None

# From Moonraker's documentation
[gcode_macro SET_ACTIVE_SPOOL]
gcode:
  {% if params.ID %}
    {% set id = params.ID|int %}
    {action_call_remote_method("spoolman_set_active_spool", spool_id=id)}
  {% else %}
    {action_respond_info("Parameter 'ID' is required")}
  {% endif %}

[gcode_macro CLEAR_ACTIVE_SPOOL]
gcode:
  {action_call_remote_method("spoolman_set_active_spool", spool_id=None)}

# From Fluidd's documentation: remember the spools over a restart
[delayed_gcode RESTORE_SELECTED_SPOOLS]
initial_duration: 0.1
gcode:
  {% set svv = printer.save_variables.variables %}
  {% for object in printer %}
    {% if object.startswith('gcode_macro ') and printer[object].spool_id is defined %}
      {% set macro = object.replace('gcode_macro ', '') %}
      {% set var = (macro + '__SPOOL_ID')|lower %}
      {% if svv[var] is defined %}
        SET_GCODE_VARIABLE MACRO={macro} VARIABLE=spool_id VALUE={svv[var]}
      {% endif %}
    {% endif %}
  {% endfor %}

# RatOS calls this after every change of toolhead
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  {% set spool = printer["gcode_macro T%s" % params.TOOLHEAD].spool_id %}
  {% if spool %}
    SET_ACTIVE_SPOOL ID={spool}
  {% else %}
    CLEAR_ACTIVE_SPOOL
  {% endif %}

# A print that starts with the toolhead that is already active changes nothing,
# so set its spool here. Add the line to your own _USER_START_PRINT if you have one
[gcode_macro _USER_START_PRINT]
gcode:
  _USER_AFTER_TOOLCHANGE TOOLHEAD={0 if printer.toolhead.extruder == 'extruder' else 1}
```

2. **Перезапусти Klipper.**
3. **Додай порожню секцію в `moonraker.conf`** і перезапусти Moonraker. Вона вмикає облік другої котушки в copy та mirror.

```ini
[spoolman_idex]
```

4. **Вибери котушку для T0 і для T1** у картці Spoolman у Fluidd. Після перезапуску вибір зберігається. Перевір обидві, навіть якщо там уже щось стоїть: може повернутися давній вибір. Вікно офіційного Fluidd перед друком котушок голів не змінює.

Варто знати:

- **Перед друком** наш Fluidd показує котушки обох голів, і їх можна там змінити. Він попередить, якщо на котушці інший матеріал, якщо філаменту менше, ніж треба на весь друк, або якщо котушки немає. Друкувати все одно можна.
- **Котушка голови головніша.** Вона замінить активну котушку, вибрану будь-де інде.
- **В офіційному Fluidd** вимкни в налаштуваннях "Show spool selection dialog on print start". Те вікно ставить лише активну котушку, і друк піде з іншої.
- **На голові немає котушки?** Тоді її філамент не рахується.
- **Нова котушка посеред друку:** вибери її для потрібної голови в тій самій картці.
- **Стара вага може бути неправильною.** Досі друк у copy та mirror рахувався лише для однієї котушки, а двоколірний — весь на одну. Зваж котушки, якими так друкував, і виправ їх у Spoolman, коли принтер не друкує.

Як це влаштовано й чому саме так: [docs/spoolman.md](docs/spoolman.md) (англійською).

## 🪝 Власний G-code під час зміни голови

Лише для IDEX. Тепер RatOS викликає `_USER_AFTER_TOOLCHANGE` щоразу, коли активується екструдер голови: від `T0` і `T1`, після паузи, у режимах copy та mirror і коли ти завантажуєш філамент. `TOOLHEAD` дорівнює 0 або 1. Додай у `printer.cfg`:

```ini
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  RESPOND MSG="Toolhead {params.TOOLHEAD} is active"
```

- **Не рухай у ньому голову й не подавай філамент.** Він може спрацювати посеред макроса RatOS.
- **Такий макрос може бути лише один.** Якщо користуєшся Spoolman, допиши свої рядки в той, що вище.
- **Він може спрацювати двічі** для тієї самої голови.

## 👥 IDEX у Fluidd

Усе це є в нашому Fluidd. Встанови його командою `ratos frontend fluidd`.

- **Кнопки режимів:** single, copy, mirror і паркування. Поточний режим підсвічено.
- **Load і Unload** питають, яка голова й температура. У copy та mirror вони не працюють, спершу перейди в single.
- **Картка екструдерів:** нагрівай, видавлюй і втягуй філамент будь-якою головою, не змінюючи активну. Видавити можна лише тоді, коли нагріті всі хотенди, що подаватимуть філамент.
- **Перевірка філаменту:** якщо завантажений тип не збігається з тим, що у файлі, Fluidd перепитає перед друком. Порівнюється тип, а не колір, і лише для друку, запущеного з Fluidd.

Повний список — у [docs/fluidd-port.md](docs/fluidd-port.md) (англійською).

## 💻 Інший вебінтерфейс

Виконай одну з команд через SSH, але не під час друку, бо Moonraker перезапуститься:

| Команда | Що отримаєш |
|---|---|
| `ratos frontend fluidd` | Наш Fluidd з функціями RatOS |
| `ratos frontend fluidd-vanilla` | Офіційний Fluidd |
| `ratos frontend fluidd-experimental` | Fluidd від RatOS, 2024 року |
| `ratos frontend mainsail` | Mainsail |

Якщо браузер і далі показує стару версію Fluidd, натисни RELOAD у повідомленні "New content available". Налаштування Fluidd команда спершу зберігає у файл; як їх повернути, написано в [docs/cli-fluidd.md](docs/cli-fluidd.md#going-back-to-older-settings) (англійською).

## 🔑 VAOC і Realtime Analysis із входом

Якщо в Moonraker увімкнено `force_logins: True`, конфігуратор бере твій вхід із Fluidd. Якщо ти там не увійшов, він попросить користувача й пароль Moonraker.
