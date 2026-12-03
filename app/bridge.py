"""Run the real proof CLI with the fixed adjudicación fixture."""
import subprocess
import sys


def main():
    if len(sys.argv) != 4:
        print('Uso: bridge.py MOTOR CATÁLOGO SALIDA', file=sys.stderr)
        return 2
    engine, catalog, output = sys.argv[1:]
    return subprocess.call([sys.executable, '-B', engine, '--catalog', catalog, '--output', output,
                            '--tramite', 'adjudicacion', '--genero', 'femenino', '--personas', '1'])


if __name__ == '__main__':
    sys.exit(main())
