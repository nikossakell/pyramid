# Λίστα φαγητών και OliveGemma

- **Ημερομηνία:** 30/12/2026
- **Κατάσταση:** ΕΦΑΡΜΟΣΤΗΚΕ στους πίνακες `data/`. Ομάδες, μερίδες και αντιστοιχίσεις «πλησιέστερο» είναι ΠΡΟΣΧΕΔΙΟ, για έλεγχο από
  διαιτολόγο.

## Αποτέλεσμα

| | Πριν | Τώρα |
|---|---|---|
| Φαγητά στη λίστα | 194 | **303** |
| Φαγητά που μπορούν να καταγραφούν (έχουν τρεις μερίδες) | 183 | **303** |
| Κατηγορίες του OliveGemma που οδηγούν σε φαγητό της λίστας | 50 από 216 | **216 από 216** |

- Οι 216 κατηγορίες είναι από το paper του μοντέλου (Zaridis κ.ά. 2026, [arXiv:2608.03428](https://arxiv.org/abs/2608.03428), Table 5)
  και βρίσκονται στο `data/olivegemma_classes.csv`.
- Το `scripts/build_olivegemma_label_map.py` σταματά αν κάποια κατηγορία μείνει χωρίς φαγητό. Το ίδιο ελέγχει και τεστ.
- Το μοντέλο γράφει ελεύθερο κείμενο. Αν δώσει όνομα έξω από τις 509 ετικέτες μας, η πρόταση έρχεται χωρίς φαγητό και το παιδί
  διαλέγει από τη λίστα.

## Πηγές

Κάθε τιμή προέρχεται από έναν από τους τρεις πίνακες του έργου: Ciqual 2025 (271 φαγητά), CoFID 2021 (18), USDA SR Legacy
(14). Δεν υπολογίστηκε καμία συνταγή και δεν συμπληρώθηκε καμία τιμή με το χέρι.

Φορτώνονται 11 τιμές ανά 100 g: ενέργεια, πρωτεΐνη, φυτικές ίνες, ασβέστιο, σίδηρος, νάτριο, βιταμίνες A, C, D, B12 και φυλλικό. Όποια
δεν δίνει η πηγή μένει άγνωστη, όχι μηδέν. Ζάχαρη, κορεσμένα λιπαρά, αλλεργιογόνα και πρόσθετα δεν φορτώνονται.

**Φαγητά με 6 ή λιγότερες από τις 11 τιμές:** Χωριάτικη σαλάτα (4), Χούμους (4), Κράκερ ολικής άλεσης (4), Δημητριακά πρωινού πίτουρο (3), Δημητριακά πρωινού ολικής σιταριού (3), Αρνί ψητό (5), Πίτα γύρος (6), Μουσακάς (6), Σουτζουκάκια (3), Λαχανοντολμάδες (5), Γαριδάκια (4), Μαρμελάδα (5), Ριζότο με τυρί (4), Μοσχάρι κατσαρόλας (6), Κοτόπουλο κοκκινιστό (4), Κρεατόπιτα (6), Ιμάμ μπαϊλντί (4), Μελιτζανοσαλάτα (4).

Ο ελληνικός πίνακας σύνθεσης (Ελληνικό Ίδρυμα Υγείας) δεν άνοιξε στις 30/12/2026: οι τρεις διευθύνσεις που δοκιμάστηκαν έδωσαν 404.

## Προς έλεγχο από διαιτολόγο

80 από τις 216 κατηγορίες οδηγούν στο **πλησιέστερο** φαγητό, όχι στο ίδιο. Σε κάποιες μετρά μόνο το κύριο υλικό.

| Φαγητό της λίστας | Κατηγορίες OliveGemma | Στοιχεία από |
|---|---|---|
| Αμυγδαλόπιτα | almond cream cake | Ciqual: Almond cake, financier, prepacked |
| Ρικότα | anthotyro | Ciqual: Ricotta cheese, from cow's milk |
| Σαρδέλες ή γαύρος ψητά | baked anchovies | Ciqual: European pilchard or sardine, grilled/pan-fried without added fat |
| Μοσχάρι κοκκινιστό | beef in tomato sauce, beef stew, beef stew french fries, beef stew with celery, beef stew with onions, beef with artichokes in egg lemon sauce, tas kebab | Ciqual: Burgundy-style beef stew, prepacked |
| Παντζάρια βραστά | beet salad | Ciqual: Beetroot, cooked |
| Μουστοκούλουρα | biscotti, moustokouloura | Ciqual: Biscuit (cookie), plain |
| Μοσχάρι κατσαρόλας | boiled beef with vegetables | Ciqual: Beef, stewing meat, cooked |
| Ραδίκια βραστά | boiled stamnagathi | USDA: Dandelion greens, cooked, boiled, drained, without salt |
| Κρεμμύδι μαγειρεμένο | bulbs | Ciqual: Onion, cooked |
| Σουπιές ή καλαμάρια μαγειρεμένα | calamari with spinach, cuttlefish with spinach | Ciqual: Squid, boiled/cooked in water |
| Κοτομπουκιές | chicken croquette applesauce | Ciqual: Chicken nuggets, breaded croquette, prepacked |
| Κοτόπουλο κοκκινιστό | chicken in red sauce | Ciqual: Chicken, Basque-style, prepacked |
| Κοτόπουλο με κάρι | chicken rice currysauce | Ciqual: Chicken with curry and coconut milk sauce, prepacked |
| Ρεβίθια | chickpea soup | Ciqual: Chick pea, boiled/cooked in water |
| Κέικ σοκολάτας με γλάσο | chocolate bundt cake | Ciqual: Chocolate cake, prepacked |
| Μπακαλιάρος ψητός | codfish plaki | Ciqual: Cod, roasted/baked |
| Μοσχάρι μπριζόλα ψητή | fettine di manzo, steak mixed salad | Ciqual: Beef, steak or beef steak, grilled/pan-fried |
| Μικρά ψάρια τηγανητά | fried anchovies, fried atherina, fried gopa, fried koutsomoura, fried marida, fried safridi | CoFID: Sprats, fried |
| Μανιτάρια | fried mushrooms | Ciqual: Button mushroom or cultivated mushroom, raw |
| Μύδια | fried mussels | Ciqual: Mussel, boiled/cooked in water |
| Πιπεριές τηγανητές | fried peppers | Ciqual: Sweet pepper, green, sautéed/pan-fried, without added fat |
| Ομελέτα | frittata | Ciqual: Omelette, plain, homemade |
| Γαλατόπιτα | galatopita | Ciqual: Semolina pudding, refrigerated |
| Αγκινάρα βραστή | greek artichoke stew | Ciqual: Artichoke, globe, cooked |
| Φασολάκια πράσινα βραστά | green bean and olive oil stew | Ciqual: French bean, boiled/cooked in water |
| Κυδώνι | grilled quince | Ciqual: Quince, raw |
| Μπακλαβάς | honey rolls | Ciqual: Baklava (oriental pastry with almonds and syrup) |
| Ιμάμ μπαϊλντί | imam bayildi | Ciqual: Riste (Eggplant, tomatoes, onions), prepacked |
| Μουσακάς | imam bayildi with mince | Ciqual: Moussaka, prepacked |
| Φέτα | kalathaki lemnos, telemes | Ciqual: Feta cheese, 70% min. from ewe's milk, 30% min. from goat's milk |
| Κεφαλοτύρι | kefalograviera, kefalotyri, ladotyri | Ciqual: Pecorino cheese, from ewe's milk |
| Αρνί ψητό | lamb fricassee | Ciqual: Lamb, chop, grilled/pan-fried (average) |
| Κολοκυθοκεφτέδες | leek fritters | Ciqual: Vegetable fritters |
| Μακαρόνια με τυρί | macaroni ham and cheese, pasta souffle with cheese | CoFID: Macaroni cheese, homemade |
| Τυρί κρέμα | manouri | Ciqual: Uncured soft cheese, spreadable, plain, in tray, from cow's milk |
| Κρεατόπιτα | meat pie | Ciqual: Meat puff pastry, prepacked |
| Σουτζουκάκια | meatball tomato sauce mashed potatoes | Ciqual: Meat balls, beef, with tomato sauce, prepacked |
| Μετσοβόνε | metsovone | Ciqual: Provolone cheese, from cow's milk |
| Αυγό βραστό | mezzo uovo | Ciqual: Egg, hard-boiled |
| Χταπόδι | octopus in vinegar sauce, octopus with macaroni | Ciqual: Octopus, common, cooked |
| Μακαρόνια με σάλτσα ντομάτας | pasta with eggplant sauce, zucchini pasta | USDA: Pasta with tomato sauce, no meat, canned |
| Πίτσα με ζαμπόν | peinirli, pizza with bacon ham and peppers | Ciqual: Pizza, ham and cheese, prepacked |
| Μακαρόνια με κιμά | penne al ragu | Ciqual: Bolognese-style pasta (spaghetti, tagliatelle…), prepacked |
| Χοιρινή μπριζόλα ψητή | pork chop fried potatoes chicory | Ciqual: Pork, chop, grilled/pan-fried |
| Χοιρινό κατσαρόλας | pork in red sauce | Ciqual: Pork, shoulder, cooked |
| Πατάτες φούρνου | potatoes in red sauce | CoFID: Potatoes, old, roasted in rapeseed oil |
| Ριζότο με τυρί | rice with pumpkin | Ciqual: Risotto, with cheeses, prepacked |
| Ρώσικη σαλάτα | russian salad | CoFID: Salad, potato, with mayonnaise |
| Σολομός | salmon leek mashed potatoes | Ciqual: Salmon, farmed, roasted/baked |
| Λουκάνικο χωριάτικο | salsiccia, sausage and peppers, sausage carrot potato, sausage with leek | USDA: Sausage, Italian, pork, mild, cooked, pan-fried |
| Γαρίδες | shrimp saganaki, shrimp salad | Ciqual: Shrimp or prawn, boiled |
| Νιόκι | strangolapretti | Ciqual: Gnocchi, from potato, cooked |
| Χαλβάς σιμιγδαλένιος | sweet semolina cake | CoFID: Halva, semolina, homemade |
| Κέικ | torta fetta | Ciqual: Butter pound cake, prepacked |
| Δαμάσκηνα | tzanera | Ciqual: Plum, flesh and skin, pitted, raw |

Ακόμη:
- Ψάρια όπως μαρίδα, γόπα και αθερίνα είναι ένα φαγητό («Μικρά ψάρια τηγανητά»), γιατί οι πηγές τα έχουν μόνο ωμά ή καθόλου.
- «Φασολάδα» και «ρεβιθάδα» βρίσκουν τα βραστά όσπρια: το λάδι και τα λαχανικά δεν μετρούν.
- Το «Κουλούρι Θεσσαλονίκης» έχει τα στοιχεία του bagel και η «Μπουγάτσα με κρέμα» του μιλφέιγ.
- 11 παλιά φαγητά δεν είχαν μερίδα και δεν καταγράφονταν (τυρόπιτα, τζατζίκι, πίτα γύρος, τοστ, ελιές κ.ά.). Πήραν μερίδα από τον Εθνικό
  Διατροφικό Οδηγό ή από παρόμοιο φαγητό του USDA.
- Κέτσαπ και μουστάρδα μπήκαν στα «Λίπη και έλαια», δίπλα στη μαγιονέζα, για να μη μετρούν ως λαχανικά.

## Τα 109 νέα φαγητά

| Φαγητό | Ομάδα | Πηγή | Κωδικός | Τιμές | Κατηγορίες OliveGemma |
|---|---|---|---|---|---|
| Αβοκάντο | fruit | Ciqual | 13004 | 11/11 | avocado |
| Ανανάς | fruit | Ciqual | 13002 | 11/11 | pineapple |
| Λεμόνι | fruit | Ciqual | 13009 | 11/11 | lemon |
| Μάνγκο | fruit | Ciqual | 13025 | 11/11 | mango |
| Γκρέιπφρουτ | fruit | Ciqual | 13040 | 11/11 | grapefruit |
| Κυδώνι | fruit | Ciqual | 13010 | 10/11 | grilled quince, raw quince |
| Μούσμουλα | fruit | Ciqual | 13564 | 11/11 | loquat |
| Σμέουρα | fruit | Ciqual | 13015 | 11/11 | – |
| Μύρτιλα | fruit | Ciqual | 13028 | 11/11 | – |
| Ροδάκινο κομπόστα | fruit | Ciqual | 13730 | 9/11 | canned peaches |
| Κομπόστα μήλου | fruit | Ciqual | 13038 | 11/11 | apple compote |
| Δαμάσκηνα αποξηραμένα | fruit | Ciqual | 13042 | 11/11 | – |
| Σπαράγγια βραστά | vegetables | Ciqual | 20349 | 9/11 | asparagus |
| Κολοκύθα μαγειρεμένη | vegetables | Ciqual | 20096 | 11/11 | pumpkin |
| Κόκκινο λάχανο ωμό | vegetables | Ciqual | 20014 | 11/11 | purple cabbage |
| Ραπανάκια | vegetables | Ciqual | 20045 | 11/11 | radish |
| Γογγύλι ωμό | vegetables | Ciqual | 20064 | 11/11 | raw turnip |
| Σκόρδο | vegetables | Ciqual | 11000 | 11/11 | fresh garlic |
| Μαϊντανός | vegetables | Ciqual | 11014 | 11/11 | parsley |
| Πιπεριά κίτρινη | vegetables | Ciqual | 20168 | 11/11 | yellow pepper |
| Γλυκοπατάτα | vegetables | Ciqual | 4102 | 11/11 | – |
| Μάραθος βραστός | vegetables | Ciqual | 20118 | 11/11 | – |
| Χορτόσουπα | vegetables | Ciqual | 25903 | 11/11 | – |
| Ντοματόσουπα | vegetables | Ciqual | 25914 | 11/11 | – |
| Κολοκυθόσποροι | nuts | Ciqual | 15064 | 11/11 | pumpkin seeds |
| Κάστανα ψητά | nuts | Ciqual | 15021 | 11/11 | – |
| Κουσκούς | refined_grains | Ciqual | 9683 | 11/11 | – |
| Κινόα | whole_grains | Ciqual | 9341 | 11/11 | – |
| Τορτίγια σιταριού | refined_grains | Ciqual | 7815 | 8/11 | – |
| Νιόκι | refined_grains | Ciqual | 25510 | 9/11 | gnocchi, strangolapretti |
| Ραβιόλια με κρέας | refined_grains | Ciqual | 25158 | 11/11 | ravioli |
| Ριζότο με τυρί | refined_grains | Ciqual | 25189 | 4/11 | rice with pumpkin, risotto |
| Καρμπονάρα | refined_grains | Ciqual | 25135 | 11/11 | carbonara |
| Κρέπα σκέτη | refined_grains | Ciqual | 23799 | 11/11 | – |
| Κρέπα με σοκολάτα | sweets_snacks | Ciqual | 23821 | 11/11 | – |
| Βάφλα | sweets_snacks | Ciqual | 23850 | 10/11 | – |
| Κοτομπουκιές | meat | Ciqual | 36027 | 11/11 | chicken croquette applesauce |
| Κοτόπουλο πανέ | meat | Ciqual | 36036 | 9/11 | breaded chicken |
| Μπέργκερ κοτόπουλο | meat | Ciqual | 25502 | 10/11 | – |
| Μοσχάρι κατσαρόλας | meat | Ciqual | 6230 | 6/11 | boiled beef with vegetables |
| Προσούτο | processed_meat | Ciqual | 28800 | 10/11 | prosciutto crudo |
| Σολομός καπνιστός | fish | Ciqual | 26037 | 11/11 | – |
| Μύδια | fish | Ciqual | 10013 | 10/11 | fried mussels |
| Τονοσαλάτα με λαχανικά | fish | Ciqual | 25601 | 10/11 | tuna salad |
| Τυρί έμενταλ | dairy | Ciqual | 12115 | 11/11 | – |
| Ρικότα | dairy | Ciqual | 19585 | 10/11 | anthotyro |
| Γιαούρτι με φρούτα | dairy | Ciqual | 19587 | 11/11 | – |
| Κεφίρ | dairy | Ciqual | 19865 | 10/11 | – |
| Κρέμα βανίλια | sweets_snacks | Ciqual | 39229 | 11/11 | – |
| Κρεμ καραμελέ | sweets_snacks | Ciqual | 39209 | 11/11 | egg flan |
| Τιραμισού | sweets_snacks | Ciqual | 19698 | 11/11 | tiramisu |
| Τσιζκέικ | sweets_snacks | Ciqual | 23001 | 11/11 | – |
| Σοκολάτα υγείας | sweets_snacks | Ciqual | 31074 | 11/11 | – |
| Λευκή σοκολάτα | sweets_snacks | Ciqual | 31010 | 11/11 | – |
| Μπάρα δημητριακών με σοκολάτα | sweets_snacks | Ciqual | 31106 | 11/11 | – |
| Καραμέλες και γλειφιτζούρια | sweets_snacks | Ciqual | 31059 | 11/11 | – |
| Νάτσος | salty_snacks | Ciqual | 38417 | 11/11 | – |
| Κέτσαπ | fats_oils | Ciqual | 11008 | 11/11 | – |
| Μουστάρδα | fats_oils | Ciqual | 11013 | 9/11 | – |
| Σούσι | fish | Ciqual | 25456 | 11/11 | – |
| Σαρδέλες ή γαύρος ψητά | fish | Ciqual | 26136 | 11/11 | baked anchovies, grilled sardines |
| Μικρά ψάρια τηγανητά | fish | CoFID | 16-219 | 8/11 | fried anchovies, fried atherina, fried gopa, fried koutsomoura, fried marida, fried safridi |
| Μπακαλιάρος τηγανητός | fish | CoFID | 16-426 | 10/11 | fried codfish |
| Γλώσσα φούρνου | fish | Ciqual | 26060 | 11/11 | sole fillet |
| Σουπιές ή καλαμάρια μαγειρεμένα | fish | Ciqual | 10037 | 9/11 | calamari with spinach, cuttlefish with spinach |
| Κοτόπουλο ψητό με πέτσα | meat | Ciqual | 36005 | 11/11 | roasted chicken |
| Κοτόπουλο βραστό | meat | Ciqual | 36031 | 11/11 | boiled chicken |
| Κοτόπουλο κοκκινιστό | meat | Ciqual | 25190 | 4/11 | chicken in red sauce |
| Κοτόπουλο με κάρι | meat | Ciqual | 25174 | 11/11 | chicken rice currysauce |
| Μοσχάρι κοκκινιστό | meat | Ciqual | 25033 | 10/11 | beef in tomato sauce, beef stew, beef stew french fries, beef stew with celery, beef stew with onions, beef with artichokes in egg lemon sauce, tas kebab |
| Χοιρινό κατσαρόλας | meat | Ciqual | 28010 | 11/11 | boiled pork, pork in red sauce |
| Γιουβέτσι | meat | CoFID | 19-483 | 10/11 | – |
| Κρεατόπιτα | meat | Ciqual | 25402 | 6/11 | meat pie |
| Σπανακόπιτα | vegetables | CoFID | 15-840 | 9/11 | spinach pie |
| Σπανακόρυζο | vegetables | CoFID | 15-842 | 9/11 | spinach and rice |
| Γεμιστά με ρύζι | vegetables | CoFID | 15-321 | 9/11 | – |
| Κολοκυθάκια με αυγά | eggs | CoFID | 15-726 | 9/11 | – |
| Ιμάμ μπαϊλντί | vegetables | Ciqual | 25196 | 4/11 | imam bayildi |
| Μελιτζανοσαλάτα | vegetables | Ciqual | 25624 | 4/11 | eggplant salad |
| Κολοκυθοκεφτέδες | vegetables | Ciqual | 25556 | 11/11 | leek fritters, zucchini fritters |
| Κολοκυθάκια τηγανητά | vegetables | CoFID | 13-587 | 9/11 | fried zucchini |
| Πιπεριές τηγανητές | vegetables | Ciqual | 20330 | 9/11 | fried peppers |
| Πράσινη σαλάτα | vegetables | Ciqual | 25604 | 11/11 | green salad |
| Λαχανικά βραστά | vegetables | Ciqual | 20499 | 11/11 | boiled vegetables |
| Αντίδια βραστά | vegetables | USDA | 168413 | 11/11 | boiled antidia |
| Βλίτα βραστά | vegetables | USDA | 169202 | 9/11 | boiled vlita |
| Κρεμμύδι μαγειρεμένο | vegetables | Ciqual | 20035 | 11/11 | bulbs |
| Κεφαλοτύρι | dairy | Ciqual | 12122 | 10/11 | kefalograviera, kefalotyri, ladotyri |
| Μετσοβόνε | dairy | Ciqual | 12716 | 11/11 | metsovone |
| Μακαρόνια με σάλτσα ντομάτας | refined_grains | USDA | 172100 | 9/11 | pasta with eggplant sauce, penne al sugo, spaghetti al sugo, tomato pasta, zucchini pasta |
| Μακαρόνια με τυρί | refined_grains | CoFID | 11-954 | 8/11 | macaroni ham and cheese, pasta souffle with cheese, pasta with cheese |
| Ρύζι τηγανητό | refined_grains | USDA | 167668 | 11/11 | fried rice |
| Ρύζι με ντομάτα | refined_grains | CoFID | 15-843 | 10/11 | – |
| Πίτσα με ζαμπόν | refined_grains | Ciqual | 25435 | 11/11 | peinirli, pizza with bacon ham and peppers |
| Κουλούρι Θεσσαλονίκης | refined_grains | Ciqual | 7258 | 11/11 | – |
| Κρουασάν με τυρί | refined_grains | USDA | 174989 | 9/11 | croissant with cheese |
| Πατάτες φούρνου | potatoes | CoFID | 13-534 | 10/11 | potatoes in red sauce |
| Πατατοκεφτέδες | potatoes | USDA | 170092 | 11/11 | potato fritters |
| Πατατοσαλάτα | potatoes | Ciqual | 25606 | 11/11 | potato salad |
| Ρώσικη σαλάτα | potatoes | CoFID | 15-874 | 10/11 | russian salad |
| Λουκάνικο χωριάτικο | processed_meat | USDA | 174586 | 11/11 | salsiccia, sausage and peppers, sausage carrot potato, sausage with leek |
| Κοτόσουπα | meat | Ciqual | 25908 | 10/11 | – |
| Μούρα | fruit | Ciqual | 13997 | 10/11 | berries |
| Κομπόστα ανανά | fruit | Ciqual | 13718 | 9/11 | pineapple compote |
| Αμυγδαλόπιτα | sweets_snacks | Ciqual | 24664 | 11/11 | almond cream cake |
| Μουστοκούλουρα | sweets_snacks | Ciqual | 24001 | 11/11 | biscotti, moustokouloura |
| Γαλατόπιτα | sweets_snacks | Ciqual | 39218 | 11/11 | galatopita |
| Χαλβάς σιμιγδαλένιος | sweets_snacks | CoFID | 17-799 | 9/11 | semolina halvah, sweet semolina cake |
| Μπουγάτσα με κρέμα | sweets_snacks | Ciqual | 24666 | 10/11 | – |

## Τι λείπει ακόμα

Παξιμάδια κριθαρένια, γιουβαρλάκια και τραχανάς δεν έχουν ούτε κοντινή πηγή (`data/missing_dishes.csv`). Δεν είναι κατηγορίες του OliveGemma.
