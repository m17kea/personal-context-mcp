"""Combined ordinary attachment, rename and nested export regression."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from personal_context_mcp.graph_export import graph_export
from personal_context_mcp import selective_export as transport


def sha(value):
    return hashlib.sha256(value).hexdigest()


def enc(value):
    return (json.dumps(value, sort_keys=True) + '\n').encode()


def logical(root):
    with transport._root(root) as fd:
        idx = transport._index(fd, transport._manifest(fd), None)
        return {row['path']: transport._contents(fd, row, None) for row in idx['files']}


class ConversationFilesExportTests(unittest.TestCase):
    def test_rename_and_nesting_with_files_preserve_bytes_and_repeat(self):
        for attach_first in (False, True):
            with self.subTest(attach_first=attach_first), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                public = base/'public'; public.mkdir()
                pasted = base/'pasted.md'
                body = b'# Captured material\n\n[Unresolved literal reference](../elsewhere.md)\n'
                pasted.write_bytes(body); pasted.chmod(0o600)
                source = {'schema': 'personal-context-visible-conversation/v1',
                          'metadata': {'id': 'parent'}, 'messages': [{'role': 'user', 'text':
                          '# Files pasted by the user:\n\n## Pasted text: '+str(pasted)+'\n\n## My request:\n'}]}
                files = {'conversations/index.md': b'# Conversations\n',
                    '_system/sources/conversations/'+sha(b'parent')+'/rollout.json': enc(source),
                    '_system/sources/conversations/'+sha(b'child')+'/rollout.json': enc({
                        'schema': 'personal-context-visible-conversation/v1',
                        'metadata': {'id': 'child', 'parent_thread_id': 'parent', 'agent_path': '/root/worker'},
                        'messages': [{'role': 'user', 'text': 'Check the garden'}]})}
                entries = []
                for i, (path, data) in enumerate(files.items()):
                    file = base/f'source-{i}'; file.write_bytes(data); file.chmod(0o600)
                    entries.append({'source': file, 'path': path, 'sensitivity': 'ordinary', 'group': 'synthetic'})
                transport.export_files(entries, base/'input', public_root=public)
                graph_export(base/'input', base/'flat', public_root=public, consolidate_conversations=True)
                original = logical(base/'flat')
                registry = json.loads(original['_system/graph/registry.json'])
                parent = registry['conversations'][sha(b'parent')]
                source_path = '_system/sources/conversations/'+parent['folder']+'/rollout.json'
                bindings = {'format': 'personal-context-conversation-file-bindings/v1', 'files': [{
                    'source_id': 'parent', 'source_path': source_path, 'source_sha256': sha(original[source_path]),
                    'message_index': 0, 'file_source': str(pasted), 'file_sha256': sha(body), 'name': 'pasted-text.md'}]}
                binding_file = base/'bindings.json'; binding_file.write_bytes(enc(bindings)); binding_file.chmod(0o600)
                start = base/'flat'
                if attach_first:
                    graph_export(start, base/'attached', public_root=public, conversation_files=binding_file)
                    start = base/'attached'; original = logical(start)
                rename = {'format': 'personal-context-conversation-renames/v1', 'conversations': [{
                    'source_id': 'parent', 'name': 'garden-planning', 'title': 'Garden planning',
                    'note_sha256': sha(original[parent['path']]), 'source_sha256': {source_path: sha(original[source_path])}}]}
                rename_file = base/'renames.json'; rename_file.write_bytes(enc(rename)); rename_file.chmod(0o600)
                graph_export(start, base/'nested', public_root=public, nest_conversations=True,
                             conversation_renames=rename_file, conversation_files=None if attach_first else binding_file)
                nested = logical(base/'nested')
                attached_path = 'conversations/garden-planning/files/pasted-text.md'
                self.assertEqual(body, nested[attached_path])
                self.assertIn(b'[Captured files](files/index.md)', nested['conversations/garden-planning/garden-planning.md'])
                self.assertIn('conversations/garden-planning/sub-agents/check-the-garden/check-the-garden.md', nested)
                pasted.unlink()
                graph_export(base/'nested', base/'repeat', public_root=public)
                self.assertEqual(nested, logical(base/'repeat'))


if __name__ == '__main__':
    unittest.main()
