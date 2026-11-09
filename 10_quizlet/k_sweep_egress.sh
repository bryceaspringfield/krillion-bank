#!/bin/bash
# Submits the answer sweep on every cluster egress address: one array a address, pinned to that address's nodes by partition and
# by excluding the partition's nodes on other addresses (node table from the efficiency skill). Processes share sweep/claims/.
#   bash k_sweep_egress.sh            (TASKS a address in TASKS_<last octet>, default 4; .30 and .31 take 1 task of 8 cores, their QOS cap)
cd /home/baspring/projects/independent/krillion/10_quizlet
R=/home/baspring/.claude/skills/efficiency/reference/cluster_nodes.csv
declare -A PART=([30]=mit_data_transfer [31]=mit_data_transfer [81]=sched_mit_sloan_interactive_r8
                 [82]=ou_sloan_interactive,sched_mit_sloan_interactive_r8 [83]=mit_normal,mit_preemptable)
mine() { awk -F, -v a="18.13.54.$1" 'NR>1 && $13==a {print $1}' $R | sort -u; }
base=0
for a in 82 81 83 30 31; do
  p=${PART[$a]}; others=$(comm -23 <(sinfo -h -p "$p" -N -o '%N' | sort -u) <(mine $a) | paste -sd,)
  # 16 processes a task on 4 cores: a 16-process test kept 1.7 cores busy, since the processes wait on the network
  if [ $a = 30 ] || [ $a = 31 ]; then c=8; n=1; else c=4; n=$(eval echo \${TASKS_$a:-4}); fi
  case " ${ONLY:-30 31 81 82 83} " in *" $a "*) ;; *) base=$((base + n * 16)); continue;; esac
  j=$(sbatch --parsable -J krillion_sweep_$a -p $p ${others:+--exclude=$others} -c $c --mem=4G -t 16:00:00 \
      --array=0-$((n - 1)) --export=ALL,BASE=$base,P=16,TOTAL=$((n * 16 * 64)) k_sweep.sbatch)
  echo "18.13.54.$a job $j: $n tasks of $c processes, from process $base"
  base=$((base + n * 16))
done
