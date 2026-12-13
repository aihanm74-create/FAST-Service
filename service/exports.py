from io import BytesIO
from django.http import HttpResponse

def export_logs(logs, kind):
    headers = ['Date','Equipment','Engineer','Cost (KZT)','Work']
    rows = [[x.performed_at,x.asset.title,str(x.engineer or ''),x.cost,x.summary] for x in logs]
    out=BytesIO()
    if kind=='xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb=Workbook(); ws=wb.active; ws.title='Maintenance'; ws.append(headers)
        for row in rows:
            ws.append(row)
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str): cell.data_type='s'
        for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='245747')
        for col,width in zip('ABCDE',[15,32,24,20,65]): ws.column_dimensions[col].width=width
        ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions; wb.save(out)
        mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from pathlib import Path
        from xml.sax.saxutils import escape
        import os
        candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf',Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
        font=next((p for p in candidates if p.exists()),None)
        if not font: return HttpResponse('Unicode font unavailable',status=503)
        pdfmetrics.registerFont(TTFont('ReportUnicode',str(font)))
        style=getSampleStyleSheet()['Normal']; style.fontName='ReportUnicode'; style.leading=15
        story=[Paragraph('FAST Service — Maintenance report',style),Spacer(1,12)]
        for row in rows:
            story.extend([Paragraph(escape(' | '.join(map(str,row[:4]))),style),Paragraph(escape(str(row[4])),style),Spacer(1,10)])
        SimpleDocTemplate(out).build(story); mime='application/pdf'
    response=HttpResponse(out.getvalue(),content_type=mime); response['Content-Disposition']=f'attachment; filename="maintenance.{kind}"'; return response
