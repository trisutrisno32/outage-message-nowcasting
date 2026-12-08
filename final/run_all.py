"""Run the final-results stages and write a log. Usage: python -m final.run_all [stage ...]"""
import sys, time, json
from . import stages as S

def main(which):
    E, G, uidx, cmax, con = S.load()
    log = {}
    plan = {'s1': lambda: S.s1_label_consistency(E, G, uidx, cmax, con), 's2': lambda: S.s2_invariance(E, G, uidx, cmax, con),
            's3': lambda: S.s3_refit_main(E), 's4': lambda: S.s4_headline(E), 's5': lambda: S.s5_ablation(E),
            's6': lambda: S.s6_loco(E), 's7': lambda: S.s7_capacity(E, G, uidx, cmax, con)}
    for k in (which or list(plan)):
        t = time.time(); r = plan[k](); log[k] = round(time.time() - t, 1)
        print(f'== {k} done in {log[k]} s', flush=True); print(r if not isinstance(r, tuple) else r[0], flush=True)
    print('timings (s):', json.dumps(log))

if __name__ == '__main__':
    main(sys.argv[1:])
