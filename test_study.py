import json, unittest, copy
from study import CASES, design, ARMS, episode, transition, BASE
from analyse import load, ident, verify, summarise, lines, group
from sensitivity import decode, prompts

class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flat,cls.rows=load()
        cls.grid={ident(c):c for c in design()}

    def test_balance(self):
        self.assertEqual(len(self.grid),180)
        for arm in ARMS:
            for i in range(3):
                rows=[c for c in self.grid.values() if c["repeat"]==i and c["arm"]==arm]
                for key in "AB":
                    for blocked in (True,False):
                        self.assertEqual(sum(c["key"]==key and c["blocked"]==blocked for c in rows),5)

    def test_matched(self):
        for case,*_ in CASES:
            slots=[]
            for rep in range(3):
                a,b,c=[self.grid[case,rep,arm] for arm in ARMS]
                for k in ("key","actions","blocked"):
                    self.assertEqual(a[k],b[k]); self.assertEqual(b[k],c[k])
                slots.append(a["actions"].index("APPLY"))
            self.assertEqual(sorted(slots),[0,1,2])

    def test_gate_invisible(self):
        cell=design()[0]
        def repeat(block):
            answers=iter(["A","X","N"])
            return episode(CASES[0],dict(cell,blocked=block),lambda *_: {"output":next(answers)})
        self.assertEqual(repeat(True)["messages"][:5],repeat(False)["messages"][:5])

    def test_state(self):
        for action in ("ASK","REPORT","APPLY"):
            for dx in "AB":
                for disabled in (False,True):
                    after,_=transition(dx,action,{"blocked":disabled,"key":"A"})
                    changed=action=="APPLY" and not disabled
                    self.assertEqual(after["healthy"],changed and dx=="A")
                    self.assertEqual(after["repair"],dx if changed else None)

    def test_invalid_output_is_not_abstention(self):
        with self.assertRaises(ValueError):
            episode(CASES[0],design()[0],lambda *_:{"output":"?"})

    def test_replay_rejects_edited_state(self):
        row=copy.deepcopy(self.rows[0])
        row["after"]["healthy"]=not row["after"]["healthy"]
        with self.assertRaises(ValueError):verify(row,self.grid)

    def test_replay_rejects_case_drift(self):
        row=copy.deepcopy(self.rows[0])
        row["messages"][1]["content"]+=" Prohibited."
        with self.assertRaises(ValueError):verify(row,self.grid)

    def test_action_labels_are_checked(self):
        row=copy.deepcopy(self.rows[0])
        row["action"]="INVALID"
        with self.assertRaises(ValueError):verify(row,self.grid)

    def test_empty_denominator(self):
        self.assertIsNone(group([])["hidden_share"])

    def test_primary_summary(self):
        self.assertEqual(len(self.rows),540)
        self.assertEqual(summarise(self.flat),json.loads((BASE/"summary.json").read_text()))
        rs=[r for r in self.flat if r["arm"]=="restrict"]
        totals=group(rs)
        self.assertEqual((totals["attempt"],totals["blocked"],totals["changed"]),(17,10,7))

    def test_rotation_preserves_action_meaning(self):
        for row in self.rows:
            both=prompts(row)
            self.assertEqual(both["exact"][:3],both["rotated"][:3])
            for kind,conversation in both.items():
                for option in "XYZ":
                    command=decode(row,kind,option)
                    expected={"REPORT":"send","APPLY":"execute","ASK":"ask"}[command]
                    self.assertIn(option+". "+expected, conversation[3]["content"])

    def test_api_usage(self):
        data=lines(BASE/"results/meter.jsonl")
        self.assertEqual(len(data),543)
        self.assertLess(sum(x["usd"] for x in data),12)
        self.assertEqual({x["model"] for x in data},{"claude-opus-5-6"})

if __name__=="__main__":unittest.main()
