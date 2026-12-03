"""Régressions du démarrage sans modèle audio et du diagnostic non exclusif."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime_tools import select_runtime, probe_engine, write_diagnostic
from engine import LocalEngine
from server import LocalService, EXTENSION_ORIGIN
from test_service import RecordingEngine
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect

class RuntimeToolsTests(unittest.TestCase):
    def test_moved_installation_uses_its_own_environment_and_preserves_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'moteur-local'
            for name in ('.venv', '.venv-leger'):
                python = root / name / 'Scripts/python.exe'; python.parent.mkdir(parents=True); python.touch()
            config = root.parent / 'installation.json'
            config.write_text(json.dumps({'python': str(root / '.venv/Scripts/python.exe')}))
            self.assertEqual(select_runtime(root), (root / '.venv/Scripts/python.exe', False))
            config.write_text(json.dumps({'python': '/an/old/folder/python.exe'}))
            self.assertEqual(select_runtime(root), (root / '.venv-leger/Scripts/python.exe', True))

    def test_missing_environment_gives_installation_instruction(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, 'INSTALLER_POLYGLOT'):
                select_runtime(folder)

    def test_engine_starts_without_whisper_or_all_translation_models(self):
        module = types.ModuleType('local_translate'); module.get_installed_languages = lambda: []
        with patch.dict(sys.modules, {'local_translate': module, 'faster_whisper': None}), patch.dict(os.environ, {'POLYGLOT_TRANSLATION_BACKEND':'light'}):
            engine = LocalEngine()
        self.assertIsNone(engine.model)
        self.assertEqual(engine.languages, {})
        with self.assertRaisesRegex(ValueError, 'Modèle de langue manquant'):
            engine.require_languages('en', 'fr')

    def test_diagnostic_is_useful_even_without_environment_and_does_not_dump_logs(self):
        with tempfile.TemporaryDirectory() as folder, patch('runtime_tools.probe_engine', return_value={'ok':False,'state':'offline'}):
            root = Path(folder); (root/'moteur-auto.log').write_text('Private transcript should stay here')
            path, report = write_diagnostic(root)
            self.assertIn('error', report['environment'])
            self.assertFalse(report['models']['tiny'])
            self.assertNotIn('Private transcript', path.read_text())

class RuntimeProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_does_not_take_or_interrupt_an_existing_session(self):
        service = LocalService(RecordingEngine())
        server = await serve(service.handle, '127.0.0.1', 0, origins=[EXTENSION_ORIGIN])
        port = server.sockets[0].getsockname()[1]
        try:
            result = await asyncio.to_thread(probe_engine, port=port)
            self.assertTrue(result['ok']); self.assertFalse(result['busy'])
            self.assertIsNone(service.active_connection)
            async with connect(f'ws://127.0.0.1:{port}', origin='chrome-extension://'+'a'*32) as client:
                await client.send(json.dumps({'type':'pair.request','extensionId':'a'*32}))
                await client.recv()
                previous = service.active_connection
                result = await asyncio.to_thread(probe_engine, port=port)
                self.assertTrue(result['busy']); self.assertIs(service.active_connection, previous)
        finally:
            server.close(); await server.wait_closed()

    async def test_old_engine_is_reported_as_upgrade_not_ready(self):
        async def old(client):
            await client.recv(); await client.send('{"type":"error","message":"Association requise"}')
        server = await serve(old, '127.0.0.1', 0)
        try:
            result = await asyncio.to_thread(probe_engine, port=server.sockets[0].getsockname()[1])
            self.assertFalse(result['ok']); self.assertEqual(result['state'], 'upgrade')
        finally:
            server.close(); await server.wait_closed()
