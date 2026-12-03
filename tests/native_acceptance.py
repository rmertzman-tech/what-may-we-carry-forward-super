from playwright.sync_api import sync_playwright
from pathlib import Path
import hashlib,json,re,threading,http.server,functools
root=Path.cwd()
assert hashlib.sha1(b'blob '+str(len((root/'index.html').read_bytes())).encode()+b'\0'+(root/'index.html').read_bytes()).hexdigest()=='377935277472b3876fed0a59bf70423cf5020272'
m=json.loads(re.search(r'window.PHIL_HIST_MANIFEST\s*=\s*(\{.*?\});\s*</script>',(root/'index.html').read_text(),re.S).group(1))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{srv.server_port}/index.html'
checks={}
def ck(name,ok):
 checks[name]=bool(ok)
 print(name, 'PASS' if ok else 'FAIL',flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True)
 ctx=b.new_context(accept_downloads=True,viewport={'width':1200,'height':900})
 errors=[]
 def page():
  p=ctx.new_page();p.set_default_timeout(10000);p.on('dialog',lambda d:d.accept());p.on('pageerror',lambda e:errors.append(str(e)));return p
 p=page()
 def go(id,tab='inquire'):
  p.goto(url+'#node='+id+'&tab='+tab)
  p.wait_for_function('(t)=>document.querySelector("#nodeTitle").textContent===t',arg=next(n['title'] for n in m['nodes'] if n['id']==id))
  p.wait_for_function('(t)=>document.querySelector("#pane-"+t).classList.contains("active")',arg=tab)
 def settle():
  p.wait_for_timeout(900)
  p.wait_for_function("document.querySelector('#saveStatus').classList.contains('ok')")
 try:
  go('ch01')
  ck('26 nodes',len(m['nodes'])==26)
  links=p.evaluate('()=>window.PHIL_HIST_SUPER4_INTERNALS.blankMap().pressbooks_links')
  ck('26 bindings 25 readings',len(links)==26 and len(set(links.values()))==25 and links['intC']==links['ch04'])
  for n in m['nodes']:
   go(n['id'])
   ck(n['id']+' central route',p.locator('#nodeTitle').inner_text()==n['title'])
   if n.get('legacy_mapbook'):
    q=page()
    r=q.goto(p.locator('#nativeMapbook').evaluate('(a)=>a.href'))
    ck(n['id']+' native load',r.status==200 and q.locator('main').count()==1)
    if n['id']=='intC':ck('bridge C fragment',q.locator('#intervention-c').count()==1)
    dest='ch04' if n['id']=='intC' else n['id']
    ck(n['id']+' return target',q.locator('.super3-return-bar a').evaluate('(a)=>a.href')==url+'#node='+dest+'&tab=inquire')
    q.locator('.super3-return-bar a').click()
    q.wait_for_function('(t)=>document.querySelector("#nodeTitle")?.textContent===t',arg=next(x['title'] for x in m['nodes'] if x['id']==dest))
    ck(n['id']+' return execution',True)
    q.close()
  go('ch01');q=page();q.goto(p.locator('#nativeMapbook').evaluate('(a)=>a.href'))
  for k,v in [('first_problem','Synthetic native first problem'),('first_answer','Synthetic first answer'),('first_limit','Synthetic first limit')]:q.locator('#'+k).fill(v)
  q.locator('#preserveBtn').click()
  q.locator('#ledger_adds').fill('Synthetic native carry')
  q.wait_for_timeout(500)
  with q.expect_download() as d:q.locator('#super3ExportBtn').click()
  exchange=json.loads(Path(d.value.path()).read_text())
  ck('native JSON download',exchange.get('schema')=='PHIL-HIST-NATIVE-EXCHANGE-1')
  q.close();p.reload();p.wait_for_function("!document.querySelector('#importNativeBtn').disabled")
  p.locator('#importNativeBtn').click()
  p.wait_for_function("document.querySelector('#f_first_map').value.includes('Synthetic native first problem')")
  ck('native actual import',True)
  p.locator('#f_carry_forward').fill('Synthetic historical carry')
  settle();p.reload();p.wait_for_function("document.querySelector('#f_carry_forward')?.value==='Synthetic historical carry'")
  ck('ledger reload',True)
  p.locator('#markReadyBtn').click();p.locator('#markReopenBtn').click();ck('REOPEN', 'reopen' in p.locator('#completionPill').get_attribute('class'))
  p.locator('#markReadyBtn').click();ck('ready restored','ready' in p.locator('#completionPill').get_attribute('class'));settle()
  go('intC');p.locator('#f_carry_forward').fill('Synthetic bridge carry');settle()
  go('lab01');p.locator('#loadInheritedTools').click();ck('historical and bridge inheritance',all(x in p.locator('#f_inherited_tools').input_value() for x in ['Synthetic historical carry','Synthetic bridge carry']))
  p.locator('#f_present_task').fill('Synthetic lab task');settle()
  for k,v in m['profiles'].items():
   p.locator('#routeProfile').select_option(k);settle();ck('profile '+k,p.locator('#nav button').count()==len(v['nodes']))
  p.locator('#routeProfile').select_option('reference_full');settle();go('ch01','data')
  p.locator('#runTestsBtn').click();p.wait_for_function("document.querySelector('#testSummary').textContent.includes('recovery checks passed')")
  summary=p.locator('#testSummary').inner_text();print(summary,flush=True)
  ck('built-in harness',summary.startswith('19/19') and p.locator('#testResults .test-row').count()==19 and p.locator('#testResults .test-fail').count()==0 and p.locator('#testResults .test-pass').count()==19)
  with p.expect_download() as d:p.locator('#exportFull').click()
  saved=json.loads(Path(d.value.path()).read_text())
  ck('typed record preservation',saved['foundation_ledger']['ch01']['carry_forward']=='Synthetic historical carry' and saved['intervention_bridge_notes']['intC']['carry_forward']=='Synthetic bridge carry' and saved['laboratory_application_records']['lab01']['present_task']=='Synthetic lab task')
  ck('native snapshot retained',saved['node_records']['ch01']['native_detail']['first_map_preserved']['problem']=='Synthetic native first problem')
  p.locator('#importFile').set_input_files({'name':'synthetic-exchange.json','mimeType':'application/json','buffer':json.dumps(exchange).encode()})
  p.wait_for_function("!document.querySelector('#importActions').classList.contains('hidden')")
  ck('native exchange merge only',p.locator('#importReplace').is_disabled())
  p.locator('#importMerge').click();settle()
  go('ch01');ck('resident carry survives exchange',p.locator('#f_carry_forward').input_value()=='Synthetic historical carry')
  p.set_viewport_size({'width':390,'height':844})
  ck('central mobile width',p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
  for n in m['nodes']:
   if not n.get('legacy_mapbook'):continue
   q=page();q.set_viewport_size({'width':390,'height':844});q.goto(url.rsplit('/',1)[0]+'/'+n['legacy_mapbook'])
   ck(n['id']+' mobile width',q.evaluate('document.documentElement.scrollWidth<=innerWidth+1'));q.close()
  ck('no uncaught JS errors',not errors)
 except Exception as e:
  ck('execution completed',False);print(repr(e),flush=True)
 finally:
  b.close()
print(json.dumps({'checks':checks,'errors':errors,'pass':all(checks.values())},indent=2),flush=True)
assert checks and all(checks.values())
