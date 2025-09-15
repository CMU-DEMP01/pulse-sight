import ast, sys
p = r'c:\Users\User\Downloads\PulseSight\twitter_scraper.py'
with open(p, 'r', encoding='utf-8') as f:
    src = f.read()
try:
    ast.parse(src, filename=p)
    print('OK: syntax parse passed')
except Exception as e:
    print('SYNTAX ERROR:', e)
    sys.exit(1)
