wrist_classifier_pamap2.ipynb - trains the classifier and exports it for the watch
  1. colab.research.google.com > File > Upload notebook > this file.
  2. Folder icon on the left > upload the 9 CSVs from data/pamap2_wrist_csv.
  3. Runtime > Run all.
  Output: leave-one-subject-out results, before/after table, never-trained-activity table,
  then downloads activity_model.h (for the watch) and replay.bin (for the SD card).
  If you retrain, replace BOTH files in firmware; they carry a matching model id.

build_wrist.py - rebuilds data from the raw PAMAP2 .dat files
  python build_wrist.py path/to/subject*.dat     (writes compressed .csv.gz files)

Thigh unit and sensor fusion (Nov 19 - Dec 10, 2026)
harth_thigh_check.py      thigh sensor alone on the public HARTH data (22 people, leave one out)
thigh_model_public.py     trains the watch's thigh model on HARTH, tests it on selfBACK, and writes
                          firmware/ActivityClassifier/activity_model_thigh.h
selfback_fusion_check.py  wrist vs thigh vs fused on selfBACK (both sensors worn together, 9 people);
                          results in evidence/C9_fusion/
train_fusion.py           the same comparison from your own SD recordings, and a thigh model
                          retrained on them (Gate 2 condition 1)
score_gate2_runs.py       Gate 2 PoC scoring of scripted prototype runs:
                          python score_gate2_runs.py run1.csv run2.csv run3.csv --out gate2
                          results in evidence/gate2/
Each script explains its inputs at the top (python <script> --help).
