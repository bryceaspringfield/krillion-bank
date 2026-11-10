# The pool starts this file (kio_pool.py CODE watches it and kio_fleet.sbatch, restarting a group when either changes); the bots live in
# kio_bots.py, which restarts itself in place once its bots finish their games when it or io_common.py changes (2026-11-09), so code
# edits go to kio_bots.py and never stop a game. Edit this launcher only to change how a group starts.
import os, runpy, sys
sys.argv[0] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kio_bots.py')
runpy.run_path(sys.argv[0], run_name='__main__')
