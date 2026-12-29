"""The fast search runs inside script.skinvariables, where "resources.lib" is not
ours. Everything it needs must load there (resources/lib/quicksearch.py, OURS)."""
import importlib.util
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
for name in [n for n in sys.modules if n.split('.')[0] == 'resources']:
    del sys.modules[name]
theirs, lib = types.ModuleType('resources'), types.ModuleType('resources.lib')
theirs.lib, theirs.__path__, lib.__path__ = lib, [], []
sys.modules.update({'resources': theirs, 'resources.lib': lib})
path = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup', 'resources', 'lib', 'quicksearch.py')
spec = importlib.util.spec_from_file_location('kp_quicksearch', path)
quick = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quick)
for name in quick.OURS:
    quick._load(name)
assert callable(lib.rows.listitem) and callable(lib.ratings.title_key)
print('search_load: ok')
