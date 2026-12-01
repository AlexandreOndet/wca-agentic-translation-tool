"""Optional local Chrome test; does not install or download browsers."""
from contextlib import contextmanager
import os
import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer

from test_review import fixture
from test_workspace import downloads
from test_locales import locale_download
from unittest.mock import Mock, patch
from workspace import Workspace
from demo import DemoClient
from core import Review, ReviewError
from server import make_handler
from connections import Connections
from locales import convert_units
# unittest runs a module's setUpModule, so this import keeps LIBRETRANSLATE_URL and LIBRETRANSLATE_API_KEY from the developer's shell out of these tests too.
from test_libretranslate import setUpModule


CHROME_STARTUP_TIMEOUT = 20


def wait_for_devtools(proc, port_file):
    deadline = time.monotonic() + CHROME_STARTUP_TIMEOUT
    while proc.poll() is None and time.monotonic() < deadline:
        try:
            # Wait for a complete port line. Chrome can create the file before writing it.
            port, newline, _ = port_file.read_text(encoding='utf-8').partition('\n')
        except FileNotFoundError:
            port, newline = '', ''
        if newline and port.isascii() and port.isdecimal() and 0 < int(port) <= 65535:
            return int(port)
        time.sleep(0.1)
    return None


@contextmanager
def chrome_devtools(chrome, root):
    failures = []
    for attempt in (1, 2):
        # A failed launch can leave a profile lock or a stale port file.
        profile = root / f'chrome-{attempt}'
        preferences = profile / 'Default' / 'Preferences'
        preferences.parent.mkdir(parents=True)
        preferences.write_text(json.dumps({'download': {'default_directory': str(root / 'downloads')}}), encoding='utf-8')
        args = [
            chrome, '--headless=new', '--no-sandbox', '--disable-gpu',
            '--disable-dev-shm-usage', '--no-first-run', '--disable-background-networking',
            '--disable-component-update', '--remote-debugging-port=0',
            f'--user-data-dir={profile}', 'about:blank',
        ]
        log_path = root / f'chrome-{attempt}.log'
        with log_path.open('wb') as log:
            proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=log)
        try:
            port = wait_for_devtools(proc, profile / 'DevToolsActivePort')
            if port is not None:
                yield port
                return
            code = proc.poll()
            reason = f'did not publish a DevTools port within {CHROME_STARTUP_TIMEOUT}s' if code is None else f'exited with status {code}'
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        with log_path.open('rb') as log:
            log.seek(max(0, log_path.stat().st_size - 4096))
            diagnostics = log.read().decode('utf-8', errors='replace').strip()
        failures.append(f'Attempt {attempt} {reason}.\n{diagnostics or "(Chrome stderr was empty.)"}')
    raise AssertionError('Chrome did not open DevTools.\n' + '\n'.join(failures))


class ChromeStartupTests(unittest.TestCase):
    def test_retries_startup_with_a_fresh_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            processes = [Mock(), Mock()]
            for proc in processes:
                proc.poll.return_value = None
            with patch.object(subprocess, 'Popen', side_effect=processes) as launch, \
                    patch(__name__ + '.wait_for_devtools', side_effect=[None, 9222]):
                with chrome_devtools('chrome', root) as port:
                    self.assertEqual(port, 9222)
            self.assertEqual(launch.call_count, 2)
            for attempt, call in enumerate(launch.call_args_list, 1):
                profile = root / f'chrome-{attempt}'
                self.assertIn(f'--user-data-dir={profile}', call.args[0])
                preferences = json.loads((profile / 'Default' / 'Preferences').read_text(encoding='utf-8'))
                self.assertEqual(preferences['download']['default_directory'], str(root / 'downloads'))
            for proc in processes:
                proc.terminate.assert_called_once()

    def test_reports_each_startup_failure_and_its_chrome_log(self):
        def launch(_args, *, stdout, stderr):
            stderr.write(b'test Chrome diagnostic\n')
            proc = Mock()
            proc.poll.return_value = 17
            return proc

        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, 'Popen', side_effect=launch):
            with self.assertRaisesRegex(AssertionError, r'(?s)Attempt 1 exited with status 17\.\n'
                                        r'test Chrome diagnostic.*Attempt 2 exited with status 17\.\n'
                                        r'test Chrome diagnostic'):
                with chrome_devtools('chrome', Path(tmp)):
                    self.fail('The test must not run without a DevTools port')

    def test_workflow_failure_is_not_retried(self):
        proc = Mock()
        proc.poll.return_value = None
        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, 'Popen', return_value=proc) as launch, \
                patch(__name__ + '.wait_for_devtools', return_value=9222):
            with self.assertRaisesRegex(AssertionError, 'workflow failed'):
                with chrome_devtools('chrome', Path(tmp)):
                    self.fail('workflow failed')
        launch.assert_called_once()
        proc.terminate.assert_called_once()


@unittest.skipUnless(os.environ.get('RUN_BROWSER_TESTS') == '1', 'Optional: RUN_BROWSER_TESTS=1, Chrome and Node >=22')
class BrowserTests(unittest.TestCase):
    def test_local_review_in_chrome(self):
        self.run_browser(False)

    def test_workspace_sync_and_agent_workflow(self):
        self.run_browser(True)

    def test_locales_yaml_workflow(self):
        self.run_browser('locales')

    def test_payload_json_workflow(self):
        self.run_browser('payload')

    def test_interface_language_switch_preserves_work(self):
        self.run_browser('i18n')

    def test_glossary_configuration(self):
        self.run_browser('glossary')

    def test_demo_stages_and_24_hour_times(self):
        self.run_browser('demo')

    def test_automatic_multilingual_flow(self):
        self.run_browser('automatic')

    def test_argos_connection_and_translation(self):
        self.run_browser('argos')

    def test_chatgpt_cross_site_callback_in_chrome(self):
        self.run_browser('oauth')

    def test_stale_draft_recovery_and_session_isolation(self):
        self.run_browser('recovery')

    def test_reference_language_workflow(self):
        self.run_browser('reference')

    def test_completion_reminder_lifecycle(self):
        self.run_browser('next_step')

    def test_weblate_checks_workflow(self):
        self.run_browser('checks')

    def test_consistency_workflow(self):
        self.run_browser('consistency')

    def run_browser(self, workspace_mode):
        chrome=shutil.which('google-chrome') or shutil.which('chromium')
        node=shutil.which('node')
        if not chrome or not node:
            self.skipTest('Chrome or Node unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            original=root/'original.po'; proposed=root/'propuesto.po'
            original.write_text(fixture(),encoding='utf-8')
            proposed.write_text(fixture('Buenas %s',{0:'Un rompecabezas',1:'Muchos rompecabezas'}),encoding='utf-8')
            fake_translator=None
            translators=None
            auth=None
            provider=None
            provider_thread=None
            connections=Connections(root/'.env',demo=workspace_mode in ('demo','i18n','recovery','glossary','checks','consistency'))
            if workspace_mode in ('automatic','argos'):
                native='fr:\n  stable: Déjà traduit\n  greeting: ""\n  count:\n    one: ""\n    many: ""\n    other: ""\n'
                units=[{'context':'stable','source':['Already translated'],'target':['Déjà traduit']},{'context':'greeting','source':['Hello, %{name}'],'target':['']},{'context':'count','source':['One cube','%{count} cubes'],'target':['','','']}]
                english,target,mapping=convert_units(units,native,'fr')
                client=Mock();client.env_path=root/'.env';client.download.return_value=dict(downloads(target,english),native_yaml=native,yaml_mapping=mapping)
                client.translations.return_value=[{'code':'fr','name':'French','total':3,'translated':1},{'code':'es_419','name':'Spanish','total':3,'translated':3}]
                controller=Workspace(root/'data',client)
                connections.configure({'WEBLATE_TOKEN':'fake-test-key'})
                auth=Mock();auth.status.return_value={'active':'test-account','accounts':[{'id':'test-account','email':'test@example.org','connected':True,'can_translate':True}],'error':None}
                fake_translator=Mock();fake_translator.models.return_value=[{'id':'test-model','name':'Test model'}]
                fake_translator.propose.side_effect=lambda model,context,progress=None: {'entries':[{'key':e['key'],'target':['Bonjour, %{name}'] if e['context']=='greeting' else ['Un cube','%{count} cubes','%{count} cubes'],'note':'French test'} for e in context['requested_entries']]}
                if workspace_mode=='argos':
                    from libretranslate import LibreTranslateTranslator, ManagedEngine, libretranslate_endpoint
                    from test_libretranslate import Fake
                    auth.status.return_value={'active':None,'accounts':[],'error':None};fake_translator=None
                    provider=Fake();provider.languages=[{'code':'en','name':'English','targets':['en','fr']}]
                    provider.translate=lambda q:q.replace('Hello','Bonjour').replace('One cube','Un cube')
                    provider_thread=threading.Thread(target=provider.serve_forever,daemon=True);provider_thread.start()
                    translators={'libretranslate':LibreTranslateTranslator(libretranslate_endpoint(connections),ManagedEngine('libretranslate-not-installed'))}
            elif workspace_mode=='next_step':
                new_entry='\nmsgctxt "new"\nmsgid "New key"\nmsgstr "{}"\n'
                pending=fixture()+new_entry.format('')
                complete=fixture('Hola revisada %s').replace('#, fuzzy\n','')+new_entry.format('Nueva clave')
                client=Mock();client.env_path=root/'.env'
                client.download.side_effect=[downloads(pending,pending),downloads(complete,pending),ReviewError('Test synchronization failure'),downloads(pending,pending)]
                client.translations.return_value=[{'code':'es_419','name':'Spanish','total':4,'translated':2},{'code':'fr','name':'French','total':4,'translated':2}]
                controller=Workspace(root/'data',client)
            elif workspace_mode=='reference':
                from glossary_store import GlossaryStore
                meal='\nmsgctxt "meal"\nmsgid "Breakfast at %s"\nmsgstr "{}"\n'
                client=Mock();client.env_path=root/'.env'
                target=(fixture()+meal.format('')).replace('Language: es_419','Language: fr_CA')
                client.download.return_value=downloads(target,fixture()+meal.format(''))
                client.download_reference.return_value={'target':fixture('Bonjour %s').replace('#, fuzzy\n','')+meal.format('Petit-déjeuner à %s'),'glossary':None,'metadata':{'language':{'name':'French'}}}
                client.translations.return_value=[{'code':'fr_ca','name':'French (Canada)','total':4,'translated':2},{'code':'fr','name':'French','total':4,'translated':4},{'code':'es_419','name':'Spanish','total':4,'translated':4}]
                controller=Workspace(root/'data',client)
                defaults=root/'defaults';defaults.mkdir()
                for code,word in (('fr','Petit-déjeuner'),('fr_ca','Déjeuner')):
                    (defaults/f'{code}.json').write_text(json.dumps({'version':1,'language':code,'entries':[{'source':['Breakfast'],'preferred':[word],'forbidden':[]}]}),encoding='utf-8')
                controller.glossaries=GlossaryStore(root/'data',defaults)
            elif workspace_mode=='oauth':
                client=Mock();client.env_path=root/'.env'
                controller=Workspace(root/'data',client)
                auth=Mock()
                auth.status.return_value={'active':None,'accounts':[],'error':None}
                def complete(query):
                    self.assertEqual(query,{'state':'browser-state','client_id':'browser-client','code':'browser-code'})
                    auth.status.return_value={'active':'browser-account','accounts':[{'id':'browser-account','email':'test@example.org','connected':True,'can_translate':True}],'error':None}
                auth.complete.side_effect=complete
                def disconnect():
                    auth.status.return_value={'active':'browser-account','accounts':[{'id':'browser-account','email':'test@example.org','connected':False,'can_translate':False}],'error':None}
                auth.disconnect.side_effect=disconnect
                fake_translator=Mock();fake_translator.models.return_value=[{'id':'test-model','name':'Test model'}]
            elif workspace_mode in ('demo','i18n','recovery','glossary','checks','consistency'):
                controller=Workspace(root/'data',DemoClient())
                if workspace_mode == 'glossary':
                    from glossary_store import GlossaryStore
                    defaults = root / 'defaults'
                    defaults.mkdir()
                    (defaults / 'es_419.json').write_text(json.dumps({'version': 1, 'language': 'es_419', 'entries': [
                        {'source': ['Trainee Delegate', 'Trainee Delegates'], 'preferred': ['Referencia inicial'], 'forbidden': []},
                        {'source': ['Cube'], 'preferred': ['Cubo'], 'forbidden': []},
                    ]}))
                    controller.glossaries = GlossaryStore(root / 'data', defaults)
            elif workspace_mode:
                text=fixture().replace('#, fuzzy\n','')
                new=fixture()+'\nmsgctxt \"new\"\nmsgid \"New key\"\nmsgstr \"\"\n'
                client=Mock();client.env_path=root/'.env'
                client.download.side_effect=([locale_download(pending=False),locale_download(),locale_download()] if workspace_mode=='locales' else [downloads(text,text),downloads(new,new),downloads(new,new)]) + [ReviewError('Test synchronization failure'),locale_download() if workspace_mode=='locales' else downloads(new,new)]
                if workspace_mode == 'payload':
                    from payload import convert_units as convert_payload
                    def payload_data(pending):
                        units = [{'context': 'stable', 'source': ['Untouched'], 'target': ['Sin tocar']}, {'context': 'greeting', 'source': ['Hello %s'], 'target': ['Hola %s'], 'fuzzy': pending}]
                        if pending:
                            units.append({'context': 'new', 'source': ['New key'], 'target': ['']})
                        native = json.dumps({u['context']: {'message': u['target'][0]} for u in units})
                        english, target, mapping = convert_payload(units, native)
                        return dict(downloads(target, english), native_json=native, json_mapping=mapping)
                    client.download.side_effect = [payload_data(False), payload_data(True), payload_data(True), ReviewError('Test synchronization failure'), payload_data(True)]
                client.translations.return_value=[{'code':'es_419','name':'Spanish','total':3,'translated':1}]
                controller=Workspace(root/'data',client)
            else:
                controller=Review(original,proposed,root/'data')
            server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(controller,connections=connections,auth=auth,translators=translators if translators is not None else {'chatgpt':fake_translator} if fake_translator else {}))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            if workspace_mode=='oauth':
                class ProviderHandler(BaseHTTPRequestHandler):
                    def do_GET(self):
                        if self.path.startswith('/authorize'):
                            body=b'<html><body><a id="provider-continue" href="/continue">Confirm test connection</a></body></html>'
                            self.send_response(200)
                            self.send_header('Content-Type','text/html; charset=utf-8')
                            self.send_header('Content-Length',str(len(body)))
                            self.end_headers();self.wfile.write(body)
                        elif self.path=='/continue':
                            self.send_response(303)
                            self.send_header('Location',f'http://127.0.0.1:{server.server_port}/auth/callback?state=browser-state&client_id=browser-client&code=browser-code')
                            self.send_header('Content-Length','0');self.end_headers()
                        else:
                            self.send_response(404);self.end_headers()
                    def log_message(self,*args):pass
                provider=ThreadingHTTPServer(('127.0.0.1',0),ProviderHandler)
                provider_thread=threading.Thread(target=provider.serve_forever,daemon=True);provider_thread.start()
                auth.start.return_value=f'http://localhost:{provider.server_port}/authorize'
            try:
                with chrome_devtools(chrome, root) as debug_port:
                    result=subprocess.run([node,str(Path(__file__).with_name(f'{workspace_mode}_smoke.mjs' if workspace_mode in {'glossary','recovery','reference','i18n','oauth','automatic','demo','next_step','argos','checks','consistency'} else 'workspace_smoke.mjs' if workspace_mode else 'browser_smoke.mjs')),f'http://127.0.0.1:{server.server_port}',f'http://127.0.0.1:{debug_port}', provider.url if workspace_mode=='argos' else workspace_mode if workspace_mode in ('locales', 'payload') else 'regulations'],text=True,capture_output=True,timeout=50)
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                    print(result.stdout.strip())
                    if workspace_mode=='demo':
                        # Wait for Chrome to give the export its final name.
                        export = root / 'downloads' / 'DEMO_es-419_locales_reviewed.yaml'
                        for _ in range(30):
                            if export.is_file():
                                break
                            time.sleep(.1)
                        self.assertTrue(export.is_file(), 'Chrome did not save the completed demo export in the temporary download folder')
                    if workspace_mode=='oauth':
                        self.assertEqual([call.args for call in auth.start.call_args_list],[(server.server_port,None),(server.server_port,'browser-account'),(server.server_port,None)])
                        self.assertEqual(auth.complete.call_count,3)
                        for call in auth.complete.call_args_list:
                            self.assertEqual(call.args,({'state':'browser-state','client_id':'browser-client','code':'browser-code'},))
            finally:
                if provider:
                    provider.shutdown();provider.server_close();provider_thread.join(timeout=3)
                server.shutdown();server.server_close();thread.join(timeout=3)
