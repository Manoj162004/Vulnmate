f1 = r'd:\p2\project\backend\proxy\proxy_server.py'
with open(f1, 'r', encoding='utf-8') as f:
    c1 = f.read()

c1 = c1.replace('try:\nimport', 'import')
c1 = c1.replace('try:\r\nimport', 'import')

import re
c1 = re.sub(r'MITMPROXY_AVAILABLE\s*=\s*True\s*except\s*ImportError:.*?logger.warning\([^)]+\)', 'MITMPROXY_AVAILABLE = True', c1, flags=re.DOTALL)

with open(f1, 'w', encoding='utf-8') as f:
    f.write(c1)

f2 = r'd:\p2\project\backend\agents\base_agent.py'
with open(f2, 'r', encoding='utf-8') as f:
    c2 = f.read()

c2 = c2.replace('try:\nfrom', 'from')
c2 = c2.replace('try:\r\nfrom', 'from')
c2 = re.sub(r'LANGCHAIN_AVAILABLE\s*=\s*True\s*except\s*ImportError:.*?logger.warning\([^)]+\)', 'LANGCHAIN_AVAILABLE = True', c2, flags=re.DOTALL)

with open(f2, 'w', encoding='utf-8') as f:
    f.write(c2)
