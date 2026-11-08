#!/bin/bash
#SBATCH -J krillion_paced
#SBATCH -c 1 --mem=1G -t 3-00:00:00
#SBATCH --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/logs/paced_%j.log
# The paced answer test (k_paced.py), one request at a time under the site's rate limit; resumes from paced/results.tsv.
cd /home/baspring/projects/independent/krillion
/home/baspring/.conda/envs/followup/bin/python -u k_paced.py ${NP:-100} ${NA:-500}
