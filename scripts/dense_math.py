"""Build editable DrawingML math from reviewed nested expressions."""
from xml.sax.saxutils import escape
from lxml import etree as ET

def office_math(expr, pt):
    def emit(x):
        if isinstance(x, str):
            return f'<m:r><a:rPr sz="{round(pt*100)}"><a:latin typeface="Cambria Math"/></a:rPr><m:t>{escape(x)}</m:t></m:r>'
        op,*args=x
        if op=="seq":
            return "".join(map(emit,args))
        if op=="sqrt":
            arg,=args
            return '<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>'+emit(arg)+'</m:e></m:rad>'
        if op=="paren":
            arg,=args
            return '<m:d><m:e>'+emit(arg)+'</m:e></m:d>'
        if op=="roman":
            arg,=args
            return emit(arg).replace('<m:r>', '<m:r><m:rPr><m:sty m:val="p"/></m:rPr>')
        tag,*fields={"f":"f num den","sum":"nary sub sup e","sub":"sSub e sub",
                     "sup":"sSup e sup","both":"sSubSup e sub sup","root":"rad deg e"}[op].split()
        props='<m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>' if op=="sum" else ""
        body="".join(f"<m:{k}>{emit(v)}</m:{k}>" for k,v in zip(fields,args,strict=True))
        return f"<m:{tag}>{props}{body}</m:{tag}>"
    return ET.fromstring(f'''<a14:m xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main"
    xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"
    xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><m:oMathPara><m:oMath>{emit(expr)}</m:oMath></m:oMathPara></a14:m>'''.encode())

