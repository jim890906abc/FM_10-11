#!/bin/bash
cd /home/test/Codex/gdrive_data_20261011
while read id sym name; do
  avail=$(df --output=avail -B1M / | tail -1)
  if [ "$avail" -lt 2500 ]; then echo "ABORT low disk ${avail}MB"; exit 1; fi
  echo "$(date +%T) get $sym/$name (disk avail ${avail}MB)"
  ./dl.sh $id $sym/$name || { echo "FAIL $name"; exit 1; }
  ls -l $sym/$name | awk '{print "   size",$5}'
done <<'LIST'
1SBp-ed91GJTj0-Pai-4suQnStnQGX8N6 MNQ MNQ-factor-minier-data-20260805.zip.segment-000.txt
1JqcNIpawYkLMvTXTiF0wAVI9rszbPLr- MNQ MNQ-factor-minier-data-20260805.zip.segment-001.txt
1lcb6wsRiaays70MUgi5GF_Gux87S5d_4 MNQ MNQ-factor-minier-data-20260805.zip.segment-002.txt
1O1meN81e82ONCKdz7spI8nbcd6m_7ecD MGC MGC-factor-minier-data-20260805.zip.segment-000.txt
1VrpGFbZBDIa-XxjpZacDCXkF_6Dlzp59 MGC MGC-factor-minier-data-20260805.zip.segment-001.txt
1DinHPpxOpOSj5Cvmv5sI40oUajKj0SVO MGC MGC-factor-minier-data-20260805.zip.segment-002.txt
1eC8d-BJ95SKdm_939Y4-YUabv_dzja39 MCL MCL-factor-minier-data-20260805.zip.segment-000.txt
1kM3VKOC1K3QrtL8SH8etKLRuIVaME4ys MCL MCL-factor-minier-data-20260805.zip.segment-001.txt
1vKuis6aeGGbhfD8qeBPha_sJrZoJ0pZr MYM MYM-factor-minier-data-20260805.zip.segment-000.txt
1Lu_DflcV2QoRTO2w1Je0ByhhJFnVHrRM MYM MYM-factor-minier-data-20260805.zip.segment-001.txt
LIST
echo "$(date +%T) DONE"
