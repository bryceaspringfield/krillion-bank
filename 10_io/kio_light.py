import os, runpy, sys
sys.argv[0] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kio_bots.py')
runpy.run_path(sys.argv[0], run_name='__main__')
