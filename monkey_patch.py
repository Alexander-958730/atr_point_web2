# monkey_patch.py
import urllib.parse
import django.utils.http

# Parche para easy_pdf - Soluciona el problema de urlquote
if not hasattr(django.utils.http, 'urlquote'):
    django.utils.http.urlquote = urllib.parse.quote

# También agregar urlquote_plus por si acaso
if not hasattr(django.utils.http, 'urlquote_plus'):
    django.utils.http.urlquote_plus = urllib.parse.quote_plus

# Parche para urlencode si también falta
if not hasattr(django.utils.http, 'urlencode'):
    from urllib.parse import urlencode
    django.utils.http.urlencode = urlencode

print("✅ Monkey patch aplicado para compatibilidad con easy_pdf")