import unittest
from collect_brewdog import parse_product
from normalize import canonicalize
class BrewdogTests(unittest.TestCase):
 def sample(self,**extra):return {'id':1,'title':'Example IPA','handle':'example-ipa','product_type':'Beer','tags':[],'body_html':'<p>ABV: 5.2% ABV.</p>','variants':[],**extra}
 def test_only_explicit_beer_without_hidden_or_alcohol_free_tags(self):
  self.assertIsNone(parse_product(self.sample(product_type='Clothing')))
  self.assertIsNone(parse_product(self.sample(tags=['hidden recommendation'])))
  self.assertIsNone(parse_product(self.sample(tags=['Alcohol Free'])))
 def test_source_facts_do_not_become_invented_taste_features(self):
  row=parse_product(self.sample());self.assertEqual(row['attributes']['도수'],'5.2%');self.assertEqual(row['source']['kind'],'producer');self.assertEqual(row['retailerProvidedNotes'],[]);self.assertEqual(row['tasteVerification'],'not_reviewed')
 def test_rejects_unsafe_handles_and_unknown_strength(self):
  self.assertIsNone(parse_product(self.sample(handle='../../account')))
  self.assertEqual(parse_product(self.sample(body_html='ABV: 5.2%'))['attributes']['도수'],'5.2%')
  self.assertNotIn('도수',parse_product(self.sample(body_html='Save 20% on this beer'))['attributes'])

 def test_official_source_keeps_producer_credit_without_taste_promotion(self):
  rows,_=canonicalize([parse_product(self.sample())])
  self.assertEqual(rows[0]['document']['source']['kind'],'producer')
  self.assertEqual(rows[0]['document']['source']['title'],'BrewDog · 공식 제품 정보')
  self.assertEqual(rows[0]['state'],'identity-only')
 def test_detail_only_uses_explicit_visible_labels(self):
  from enrich_brewdog import detail_attributes
  attrs=detail_attributes(b'<script>ABV 99%</script><div class="product__right"><h1>IPA</h1><div class="product-details__info">ABV 5.4%</div><h2>Ingredients</h2><p>Water, hops</p><h2>Brew sheet</h2></div><aside>ABV 99%</aside>')
  self.assertEqual(attrs,{'도수':'5.4%','원재료':'Water, hops'})
  self.assertEqual(detail_attributes(b'<p>Save 20% today</p><aside>Recommended beer ABV 99%</aside>'),{})
