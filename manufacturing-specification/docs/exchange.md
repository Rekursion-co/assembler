# Two workshops, one original

The exercise is synthetic. Zero physical achievements. Work in copies. Keep design/T1 and forms/ together on A's write-protected outbound medium. Include the trusted kit and give B the outer digest through a separately verified route. A retains its own control tooling and a separate order. Only files change hands in this dry run. Physical overlap and custody remain untested.

1. B checks the digest and runs `python -I -B check.py design/T1`. B records the 18 mm cutter and spare stock gap after inspecting the control pair. Copy forms/plan.md and agree the plan before work.
2. The synthetic plan reset1 measures seconds to remove, refit and check a pair. Use three independent resets per arm and site. Require at least 5 s conservative improvement at both sites with 1 s uncertainty per timing. Require bore intervals inside 8.40 to 8.60 mm, clear leads and no slip. Reject a damaged part. Keep material, tools other than the cutter and duty fixed. Screen waste, repair and labour separately before any real adoption. No speed, throughput or strength claim follows.
3. B tries cut pairs of 16 and 20 mm OD in separate branches with unchanged 8.5 bore and 3 mm thickness. Local simulated readings of 8.50 plus or minus 0.02 mm and clear seats qualify the substitution for this exercise alone. B sends just B-return/ in each branch. That includes the changed drawing, parameter and STEP, provenance, B readings and envelope. Never execute received code.
4. A runs the following checks from the kit root. Repeat with regression instead of benefit.

```
python -I -B check.py design/T1 --return-dir synthetic/benefit/B-return
python -I -B check.py synthetic/benefit/standalone
python -I -B check.py synthetic/regression/standalone
```

5. A compares the parent and proposed dimensions, independently sources new pairs and repeats control and candidate tests in the simulation. A.csv is separate from B.csv. In the benefit branch the conservative margin is 9 seconds at each site. Adopt S16 for the simulation only. S20 is slower, with a margin of -13 seconds. Reject it and remount the retained T1 pair. Verify T1 again, repeat the original screen and keep the failed history. Each standalone folder has the complete design. The regression folder is retained for diagnosis.

## Your own return

Copy forms/return.md for a paper or email report. For a machine exchange, run `python -I -B check.py design/T1 --draft`. Save the output as UTF-8 return.json in a new folder. Fill all empty fields using schemas/return.schema.json. Supply only changed files and inventory them using path and sha256. For each attachment use the portable command below with the actual filename.

```
python -I -c "import hashlib,pathlib,sys;print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())" B.csv
```

Check with --return-dir pointing to your folder. Keep private data off shared media. Use a channel you both agree on. A valid receipt is a starting point for review.

## Read the other demonstrations

- synthetic/wire keeps one line of our own planning table for the solid wire L. Its zero evidenced days, 14 m/day and 1,260 m at 90 days are planning data. Everything else, including 42 m stock, seller capacities, USD 1,260 priced wire and intervention costs, is assumed. Stock covers 3 days. Day 4 stops. Both sellers lose the same mill. A local proposal has no release evidence. The 1,218 m gap survives. Mill restoration at the start of the scenario restores 87 jobs. Reopening either seller in isolation restores zero. One cost is unknown. The 8 h alternative estimate assumes inputs immediately available and includes sample and duty checks. Actual recovery is unknown.
- synthetic/bootstrap/cold lacks both a crank and imported starter kit. hand adds a working crank and imported wire, bearings and magnets as one reusable starting kit for this finite exercise. installed starts with a motor and that kit. A hand winder enables rewinding, then a motor can replace the winder drive. Disconnect the previous part and repeat duty before asserting replacement. The unrelated gauge stays unavailable. Equipping another site would also require separate stock, tooling and a concurrent parent order. None is demonstrated.
- synthetic/failed retains a cracked part. uncalibrated withholds support. tradeoff shows a gain coupled to a sole-source gauge and awaits a decision. examples/third-party describes a purchased manual paper shear without registration.
