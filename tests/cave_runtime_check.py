"""Import every steamp2p module using only the modules Cave Engine ships.

Run without ``--stdlib`` so a dependency on a module Cave lacks fails loudly:

    python tools/cave_python.py --path src tests/cave_runtime_check.py
"""

import steamp2p
import steamp2p._native.api
import steamp2p._native.library
import steamp2p._native.structs
import steamp2p.launch
import steamp2p.lobby
import steamp2p.messaging
import steamp2p.session

print("steamp2p %s from %s imports cleanly on Cave's runtime" % (steamp2p.__version__, steamp2p.__file__))
