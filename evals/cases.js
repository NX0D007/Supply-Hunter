// ===== PHRASES DE TEST =====
// Chaque phrase a son résultat attendu, écrit à la main.
// Un champ absent = valeur par défaut :
//   companyType : non précisé (tous les types)    country : France
//   places : tout le pays                         site : societe.com
// product : noms acceptés pour le produit principal (singulier / pluriel ignoré)
// isControl : phrase jamais utilisée pour régler l'IA. Si elles sont moins bien
//   notées que les autres, l'IA est trop adaptée aux phrases connues.
// refused : la demande doit être refusée (pays non couvert ou aucun produit)

export default [
  // Demandes simples
  { text: 'je cherche un grossiste en emballages carton dans le Rhône', product: ['emballage carton', 'emballage en carton'], companyType: 'Grossiste', places: ['Rhône (69)'] },
  { text: 'fabricant de palettes en bois en Bretagne', product: ['palette en bois', 'palette bois', 'palette'], companyType: 'Fabricant', places: ['Bretagne'] },
  { text: 'distributeur de matériel électrique en Occitanie', product: ['matériel électrique'], companyType: 'Distributeur', places: ['Occitanie'] },
  { text: 'importateur de thé en France', product: ['thé'], companyType: 'Importateur' },
  { text: 'négociant en vin en Gironde', product: ['vin'], companyType: 'Négociant', places: ['Gironde (33)'] },
  { text: 'producteur de miel en Corse', product: ['miel'], companyType: 'Producteur', places: ['Corse'] },

  // Type de fournisseur dit autrement, ou pas dit
  { text: 'une usine qui fabrique des bouteilles en verre', product: ['bouteille en verre', 'bouteille verre'], companyType: 'Fabricant' },
  { text: 'qui importe du café en Normandie ?', product: ['café'], companyType: 'Importateur', places: ['Normandie'] },
  { text: 'acheter des tomates directement chez le producteur dans le Vaucluse', product: ['tomate'], companyType: 'Producteur', places: ['Vaucluse (84)'] },
  { text: 'il me faut des gants jetables', product: ['gant jetable'] },
  { text: 'fournisseur de chaises de bureau à Lille', product: ['chaise de bureau'], places: ['Lille'] },

  // Lieux : villes, plusieurs lieux, numéros, surnoms
  { text: 'grossiste en fleurs près de Nantes', product: ['fleur'], companyType: 'Grossiste', places: ['Nantes'] },
  { text: 'fabricant de meubles à La Rochelle', product: ['meuble'], companyType: 'Fabricant', places: ['La Rochelle'] },
  { text: 'grossiste en carrelage en Isère, en Savoie et en Haute-Savoie', product: ['carrelage'], companyType: 'Grossiste', places: ['Isère (38)', 'Savoie (73)', 'Haute-Savoie (74)'] },
  { text: 'distributeur de pneus dans le 59 et le 62', product: ['pneu'], companyType: 'Distributeur', places: ['Nord (59)', 'Pas-de-Calais (62)'] },
  { text: 'grossiste en cosmétiques en région PACA', product: ['cosmétique'], companyType: 'Grossiste', places: ["Provence-Alpes-Côte d'Azur"] },
  { text: 'fabricant d\'étiquettes adhésives en région parisienne', product: ['étiquette adhésive', 'étiquette'], companyType: 'Fabricant', places: ['Île-de-France'] },

  // Belgique
  { text: 'grossiste en chocolat en Belgique', product: ['chocolat'], companyType: 'Grossiste', country: 'Belgique', site: 'kbopub.economie.fgov.be' },
  { text: 'brasseur artisanal, producteur de bière en Wallonie', product: ['bière', 'bière artisanale'], companyType: 'Producteur', country: 'Belgique', places: ['Région wallonne'], site: 'kbopub.economie.fgov.be' },
  { text: 'distributeur de vélos à Gand', product: ['vélo'], companyType: 'Distributeur', country: 'Belgique', places: ['Gand'], site: 'kbopub.economie.fgov.be' },
  { text: 'fabricant de textile dans le Hainaut et à Namur', product: ['textile'], companyType: 'Fabricant', country: 'Belgique', places: ['Hainaut', 'Namur'], site: 'kbopub.economie.fgov.be' },

  // Site demandé
  { text: 'cherche sur kompass un fabricant de pompes hydrauliques', product: ['pompe hydraulique'], companyType: 'Fabricant', site: 'kompass.com' },
  { text: 'grossiste en vaisselle à Marseille, sur les pages jaunes', product: ['vaisselle'], companyType: 'Grossiste', places: ['Marseille'], site: 'pagesjaunes.fr' },
  { text: 'importateur de jouets sur alibaba.com', product: ['jouet'], companyType: 'Importateur', site: 'alibaba.com' },
  { text: 'fabricant de cartons belge sur pappers', product: ['carton'], companyType: 'Fabricant', country: 'Belgique', site: 'Pappers.be' },

  // Fautes de frappe et langage courant
  { text: 'grosiste en vetement femme a lyon svp', product: ['vêtement femme', 'vêtement pour femme', 'vêtement de femme', 'vêtement féminin'], companyType: 'Grossiste', places: ['Lyon'] },
  { text: 'salut j\'ouvre un resto à Bordeaux et je veux un grossiste pour les serviettes en papier', product: ['serviette en papier', 'serviette papier'], companyType: 'Grossiste', places: ['Bordeaux'] },

  // À refuser
  { text: 'fabricant de carrelage en Espagne', refused: true },
  { text: 'grossiste en épices au Maroc', refused: true },
  { text: 'bonjour, tu peux m\'aider ?', refused: true },

  // Phrases de contrôle
  { text: 'grossiste en huile d\'olive dans les Bouches-du-Rhône', product: ['huile d\'olive'], companyType: 'Grossiste', places: ['Bouches-du-Rhône (13)'], isControl: true },
  { text: 'fabricant de cuisines sur mesure à Strasbourg', product: ['cuisine sur mesure'], companyType: 'Fabricant', places: ['Strasbourg'], isControl: true },
  { text: 'je voudrais des cartouches d\'encre pour imprimante', product: ['cartouche d\'encre pour imprimante', 'cartouche d\'encre', 'cartouche d\'encre imprimante'], isControl: true },
  { text: 'distributeur de produits d\'entretien en Île-de-France sur europages', product: ['produit d\'entretien'], companyType: 'Distributeur', places: ['Île-de-France'], site: 'europages.fr', isControl: true },
  { text: 'importateur de riz basmati en France', product: ['riz basmati'], companyType: 'Importateur', isControl: true },
  { text: 'grossiste en matériel médical à Liège', product: ['matériel médical'], companyType: 'Grossiste', country: 'Belgique', places: ['Liège'], site: 'kbopub.economie.fgov.be', isControl: true },
  { text: 'producteur de fromage de chèvre dans la Drôme', product: ['fromage de chèvre'], companyType: 'Producteur', places: ['Drôme (26)'], isControl: true },
  { text: 'qui vend en gros des tee shirts en coton bio dans le 33', product: ['tee shirt en coton bio', 't-shirt en coton bio', 'tee shirt coton bio'], companyType: 'Grossiste', places: ['Gironde (33)'], isControl: true },
  { text: 'fabricant de portes blindées belge, cherche sur infobel', product: ['porte blindée'], companyType: 'Fabricant', country: 'Belgique', site: 'infobel.be', isControl: true },
  { text: 'fournisseur de tapis en Turquie', refused: true, isControl: true }
];
