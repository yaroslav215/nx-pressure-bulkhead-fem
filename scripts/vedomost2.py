# Ведомость толщин по зонам для любого варианта: python vedomost2.py <модуль данных var_sem|var_glz> <out.docx>
import sys, importlib
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

V = importlib.import_module(sys.argv[1]); OUT = sys.argv[2]; N = V.N
d = Document()
st = d.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
sec = d.sections[0]
sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Cm(29.7), Cm(21)
sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(2), Cm(1.5), Cm(1.5), Cm(1.5)


def shade(cell, rgb):
    pr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), '%02X%02X%02X' % rgb); pr.append(sh)


def put(cell, text, bold=False, center=True, color=None):
    cell.text = ''; p = cell.paragraphs[0]; r = p.add_run(str(text)); r.bold = bold; r.font.size = Pt(10)
    if color: r.font.color.rgb = RGBColor(*color)
    if center: p.alignment = WD_ALIGN_PARAGRAPH.CENTER


d.add_paragraph('Таблица 1 – Ведомость толщин гермошпангоута по зонам (%s, группа С-32, вариант %s)' % (V.WHO, V.VAR))
head = ['№', 'Цвет зоны (номер в палитре NX)', 'Назначение зоны'] + ['Итер. %d' % i for i in range(1, N + 1)] + ['Смещение оболочки']
t = d.add_table(rows=1, cols=len(head)); t.style = 'Table Grid'
for c, h in zip(t.rows[0].cells, head): put(c, h, bold=True)
sub = t.add_row().cells
for i in range(len(head)): put(sub[i], 't, мм' if 3 <= i < 3 + N else '')
for n, (num, name, rgb, what, th) in enumerate(V.ZONES, 1):
    r = t.add_row().cells
    put(r[0], n); put(r[1], '%s (%d)' % (name, num), color=(255, 255, 255) if sum(rgb) < 300 else None); shade(r[1], rgb)
    put(r[2], what, center=False)
    for i, v in enumerate(th): put(r[3 + i], v, bold=(i == N - 1))
    put(r[3 + N], 'наружу на t/2 = %s мм' % ('%g' % (th[-1] / 2)).replace('.', ',') if num in V.SKIN else 'нет (по срединной поверхности)')
for label, vals in (('Напряжение по Мизесу, МПа ([σ] = %d)' % V.ALLOW, V.VM), ('Наихудшее главное, МПа (|σ| ≤ %d)' % V.ALLOW, V.WORST),
                    ('Макс. касательное, МПа ([τ] = %d)' % V.TAU, V.SHEAR), ('Перемещение, мм', V.DISP)):
    r = t.add_row().cells
    a = r[0].merge(r[1]).merge(r[2]); put(a, label, bold=True, center=False)
    for i, v in enumerate(vals): put(r[3 + i], v, bold=(i == N - 1))
    put(r[3 + N], '')
widths = [0.8, 3.4, 6.0] + [1.8] * N + [3.4]
for row in t.rows:
    for c, w in zip(row.cells, widths): c.width = Cm(w)
for s in ('Примечания:',
          '1 Окончательная – итерация %d, напряжения во всех зонах не превышают допускаемых.' % N,
          '2 Для зон, где полка ребра прилегает к обшивке, указана суммарная толщина обшивки и полки.',
          '3 Обшивка во всех итерациях смещена толщиной наружу (ZOFFS = −t/2, нормали элементов обшивки направлены в кабину).'):
    p = d.add_paragraph(s); p.paragraph_format.space_after = Pt(0)
d.core_properties.author = V.WHO
d.save(OUT); print('saved', OUT)
