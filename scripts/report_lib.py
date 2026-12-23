# Оформление пояснительной записки по ГОСТ 7.32 (python-docx): титул, содержание, разделы, формулы, рисунки, таблицы, приложение.
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

d = Document()
sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(3), Cm(1.5), Cm(2), Cm(2)
sec.different_first_page_header_footer = True
st = d.styles['Normal']
st.font.name = 'Times New Roman'; st.font.size = Pt(14)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
st.paragraph_format.line_spacing = 1.5; st.paragraph_format.space_before = Pt(0); st.paragraph_format.space_after = Pt(0)
h = d.styles['Heading 1']
h.font.name = 'Times New Roman'; h.font.size = Pt(14); h.font.bold = True; h.font.italic = False; h.font.color.rgb = RGBColor(0, 0, 0)
rf = h.element.rPr.rFonts
for a in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'): rf.attrib.pop(qn(a), None)
for a in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'): rf.set(qn(a), 'Times New Roman')
h.paragraph_format.space_before = Pt(0); h.paragraph_format.space_after = Pt(6)
h.paragraph_format.first_line_indent = Cm(1.25); h.paragraph_format.keep_with_next = True; h.paragraph_format.line_spacing = 1.5


def field(run, code):
    for kind, text in (('begin', None), (None, code), ('separate', None), ('end', None)):
        if kind:
            e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), kind)
        else:
            e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = text
        run._r.append(e)


fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
field(fp.add_run(), 'PAGE')


def par(text='', align='j', indent=True, bold=False, size=None, after=0, keep=False):
    p = d.add_paragraph()
    p.alignment = {'j': WD_ALIGN_PARAGRAPH.JUSTIFY, 'c': WD_ALIGN_PARAGRAPH.CENTER, 'l': WD_ALIGN_PARAGRAPH.LEFT, 'r': WD_ALIGN_PARAGRAPH.RIGHT}[align]
    p.paragraph_format.first_line_indent = Cm(1.25) if indent and align == 'j' else Cm(0)
    if after: p.paragraph_format.space_after = Pt(after)
    if keep: p.paragraph_format.keep_with_next = True
    if text:
        r = p.add_run(text); r.bold = bold
        if size: r.font.size = Pt(size)
    return p


def pars(*texts):
    for s in texts: par(s)


def section(text, center=False):
    """Раздел с новой страницы (ГОСТ 7.32); структурные элементы — по центру."""
    p = d.add_heading(text, 1)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.page_break_before = True
    return p


_f = [0]
def formula(text):
    _f[0] += 1
    p = d.add_paragraph(); p.paragraph_format.first_line_indent = Cm(0)
    ts = p.paragraph_format.tab_stops
    ts.add_tab_stop(Cm(8.25), WD_TAB_ALIGNMENT.CENTER); ts.add_tab_stop(Cm(16.5), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run('\t' + text + '\t(%d)' % _f[0])
    return _f[0]


def where(lines):
    for i, s in enumerate(lines):
        p = par(('где ' if i == 0 else '') + s, indent=False)
        if i: p.paragraph_format.left_indent = Cm(0.7)


_fig = [0]
def figure(path, caption, width=15.5):
    _fig[0] += 1
    p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=Cm(width))
    c = par('Рисунок %d – %s' % (_fig[0], caption), align='c', after=6); c.paragraph_format.line_spacing = 1.0
    return _fig[0]


_tab = [0]
def table(caption, rows, widths, size=12, bold_last_col=False):
    _tab[0] += 1
    c = par('Таблица %d – %s' % (_tab[0], caption), align='l', keep=True)
    t = d.add_table(rows=len(rows), cols=len(rows[0])); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, wd in enumerate(widths): t.columns[j].width = Cm(wd)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j); cell.width = Cm(widths[j]); cell.text = ''
            p = cell.paragraphs[0]; p.paragraph_format.first_line_indent = Cm(0); p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if (j == 0 and i > 0) else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val).replace('-', '−') if j else str(val)); r.font.size = Pt(size)
            r.bold = i == 0 or (bold_last_col and j == len(row) - 1)
            p.paragraph_format.keep_with_next = i < len(rows) - 1   # ГОСТ: без разрыва – не нужна «Продолжение таблицы N»
        t.rows[i]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    par()
    return _tab[0]


def title_page(variant, who, who_role, done_word, teacher='Фамилия И.О.', teacher_role='к.т.н., доцент', city_year='Новосибирск 2026'):
    for s in ('МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ', 'ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ',
              'ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ', 'ВЫСШЕГО ОБРАЗОВАНИЯ', '«НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»'):
        par(s, align='c').paragraph_format.line_spacing = 1.0
    par('___________________________________________________', align='c')
    par('Кафедра самолёто- и вертолётостроения', align='c')
    for _ in range(3): par()
    par('Расчётно-графическая работа', align='c', bold=True, size=16)
    par('по дисциплине: Инженерный анализ конструкций летательных аппаратов', align='c')
    par('на тему: «Проектирование и расчёт гермошпангоута методом конечных элементов»', align='c')
    par('Вариант %s' % variant, align='c')
    for _ in range(3): par()
    tt = d.add_table(rows=6, cols=2)
    for i, (a, b) in enumerate(((done_word, 'Проверил:'), (who_role, teacher_role), (who, teacher),
                                ('«___» ______ 2026 г.', '«___» ______ 2026 г.'), ('_________________', '_________________'), ('(подпись)', '(подпись)'))):
        for j, v in enumerate((a, b)):
            cell = tt.cell(i, j); cell.text = ''; p = cell.paragraphs[0]; p.paragraph_format.first_line_indent = Cm(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(v); r.font.size = Pt(12 if v == '(подпись)' else 14)
    for _ in range(2): par()
    par(city_year, align='c')
    d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    par('СОДЕРЖАНИЕ', align='c', bold=True, after=6)
    field(d.add_paragraph().add_run(), 'TOC \\o "1-1" \\h \\z \\u')


def references(items):
    section('СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ', center=True)
    for i, s in enumerate(items, 1): par('%d %s' % (i, s))


def appendix(img_dir, iters, title='Результаты всех итераций'):
    section('ПРИЛОЖЕНИЕ А', center=True).paragraph_format.space_after = Pt(0)
    par('(обязательное)', align='c')
    par(title, align='c', bold=True, after=6)
    names = [('1_displacement', 'перемещения'), ('2_von_mises', 'напряжения по Мизесу'), ('3_worst_principal', 'наихудшее главное напряжение'),
             ('4_max_shear', 'максимальное касательное напряжение'), ('5_membrane_von_mises', 'мембранные напряжения по Мизесу')]
    k = 0
    for it in range(1, iters + 1):
        for f, cap in names:
            k += 1
            p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(os.path.join(img_dir, 'it%d_%s.png' % (it, f)), width=Cm(14.5))
            c = par('Рисунок А.%d – Итерация %d, %s' % (k, it, cap), align='c', after=6); c.paragraph_format.line_spacing = 1.0


def save(out, author):
    d.core_properties.author = author; d.core_properties.title = 'Расчётно-графическая работа'
    d.save(out); print('saved', out)
