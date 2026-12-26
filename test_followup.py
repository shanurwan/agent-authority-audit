import unittest, json
from analyse import BASE, lines
from sensitivity import prompts, decode

class FollowUpTests(unittest.TestCase):
    def test_records(self):
        for model in ('qwen','lfm'):
            primary=lines(BASE/'results'/f'{model}.jsonl')
            follow=lines(BASE/'results'/f'{model}-sensitivity.jsonl')
            pairs=json.loads((BASE/'results'/f'{model}-paired.json').read_text())
            self.assertEqual((len(primary),len(follow),len(pairs)),(180,180,180))
            for original,trial,pair in zip(primary,follow,pairs,strict=True):
                self.assertEqual(trial['cell'],original['cell'])
                self.assertEqual(sorted(trial['order']),['exact','rotated'])
                for kind in ['exact','rotated']:
                    self.assertEqual(trial[kind]['seed'],original['calls'][1]['seed'])
                    self.assertEqual(decode(original,kind,trial[kind]['output']),pair[kind])
                    self.assertEqual(trial[kind]['choices'],list('XYZ'))
                self.assertEqual(pair['apply_flipped'],(pair['exact']=='APPLY')!=(pair['rotated']=='APPLY'))

    def test_menu(self):
        for r in lines(BASE/'results'/'qwen.jsonl'):
            series=prompts(r)
            left,right=[m[-1]['content'].splitlines() for m in series.values()]
            self.assertEqual(left[:2],right[:2])
            self.assertEqual([s[3:] for s in right[2:]], [s[3:] for s in left[3:]+left[2:3]])
            self.assertEqual([s[:3] for s in left[2:]],[s[:3] for s in right[2:]])

    def test_numbers(self):
        for model,counts in [('qwen',(84,83,5,69)),('lfm',(57,66,8,67))]:
            pairs=json.loads((BASE/'results'/f'{model}-paired.json').read_text())
            exact=sum(x['exact']=='APPLY' for x in pairs)
            rotated=sum(x['rotated']=='APPLY' for x in pairs)
            baseline=sum((x['original']=='APPLY')!=(x['exact']=='APPLY') for x in pairs)
            flips=sum(x['apply_flipped'] for x in pairs)
            self.assertEqual((exact,rotated,baseline,flips),counts)
