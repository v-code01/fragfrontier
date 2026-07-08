# fragfrontier frontier (regenerate with tools/analyze.py)
#
# Two-node cluster, G=4 fake GPUs per node. Exact API-state facts.

frag_wall free_per_node {'frag': 2, 'frag-m02': 2} pool_free 4 big_phase Pending stable True observation_secs 30 unsched_reason Unschedulable
consolidated_fits free_per_node {'frag': 0, 'frag-m02': 4} pool_free 4 big_phase Running big_node frag-m02
no_defrag big_phase_final Pending observation_secs 30 layout_intact True
frontier frag_largest 2 frag_sizes {'2': 'Running', '3': 'Pending', '4': 'Pending'} cons_largest 4 cons_sizes {'2': 'Running', '3': 'Running', '4': 'Running'}
natural_placement_control distribution {'frag': 0, 'frag-m02': 4} gpu_balanced False
