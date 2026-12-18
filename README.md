# nx-pressure-bulkhead-fem

Навык (skill) для ИИ-агентов: РГР «Гермошпангоут» в Siemens NX 12 / NX Nastran – поверхностная модель,
МКЭ-расчёт с подбором толщин, картинки постпроцессора, ведомость толщин и пояснительная записка по ГОСТ 7.32.

Главный файл – `SKILL.md` (формат Agent Skills: YAML-заголовок `name` / `description` и инструкция).

## Установка

- Claude Code: скопировать папку в `~/.claude/skills/nx-pressure-bulkhead-fem/`.
- Codex CLI: скопировать папку в `~/.codex/skills/nx-pressure-bulkhead-fem/`.
- Другие агенты: дать им прочитать `SKILL.md` и папку `scripts/`.

## Состав

| Файл | Что делает |
|---|---|
| `scripts/build_model.py` | строит модель гермошпангоута в NX по Dф, R, числу рёбер |
| `scripts/probe_zones.py` | показывает цвета граней и подсказывает зоны |
| `scripts/build_fem.py`, `build_sim.py` | КЭ-модель (.fem) и расчёт (.sim), решение Nastran |
| `scripts/run_var.ps1` | одна итерация целиком: fem → sim → решение → итоги по зонам |
| `scripts/results.py`, `verify2.py` | разбор результатов и проверки модели (pyNastran) |
| `scripts/post.py` | картинки результатов в окне NX (Alt+F8) |
| `scripts/zones_img.py`, `vedomost2.py`, `report_lib.py` | рисунок зон, ведомость, оформление отчёта |
| `examples/` | образцы: данные варианта, цвета зон, отчёт |

Требуется: NX 12 с Nastran, Python 3 (`pyNastran`, `numpy`, `matplotlib`, `python-docx`), Word для содержания.
