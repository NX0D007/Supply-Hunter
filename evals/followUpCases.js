// ===== DEMANDES DE SUIVI À TESTER =====
// from = formulaire de départ, text = ce que l'utilisateur écrit ensuite.
// On note seulement ce qui doit changer : tout le reste doit garder sa valeur.
//   product : liste complète des produits attendus (singulier / pluriel ignoré)
//   companyType : 'tous' pour tous les types    places, sites : listes complètes
// isControl : phrase jamais utilisée pour régler l'IA (voir cases.js)
// refused : rien ne doit changer (phrase sans modification, pays non couvert)

const FORM = { precision: 'souple', customPlatform: '' };

const cardboard = {
  ...FORM, product: 'emballage carton', companyType: 'Grossiste', country: 'France',
  locationType: 'department', selectedLocations: ['Rhône (69)', 'Isère (38)'], platforms: ['societe.com']
};
const wine = {
  ...FORM, product: 'vin', companyType: 'Négociant', country: 'France',
  locationType: 'commune', selectedLocations: ['Lyon (69)'], platforms: ['societe.com', 'pappers.fr']
};
const furniture = {
  ...FORM, product: 'meuble, chaise', companyType: 'Fabricant', country: 'France',
  locationType: '', selectedLocations: [], platforms: ['europages.fr']
};
const chocolate = {
  ...FORM, product: 'chocolat', companyType: 'Producteur', country: 'Belgique',
  locationType: 'province', selectedLocations: ['Hainaut'], platforms: ['companyweb.be']
};

export default [
  // Lieux
  { from: cardboard, text: 'plutôt en Bretagne', places: ['Bretagne'] },
  { from: wine, text: 'ajoute Lille', places: ['Lyon', 'Lille'] },
  { from: cardboard, text: 'ajoute aussi la Savoie', places: ['Rhône (69)', 'Isère (38)', 'Savoie (73)'] },
  { from: cardboard, text: 'enlève l\'Isère', places: ['Rhône (69)'] },
  { from: wine, text: 'finalement dans toute la France', places: [] },
  { from: furniture, text: 'seulement en Normandie', places: ['Normandie'] },
  { from: wine, text: 'et Paris aussi', places: ['Lyon', 'Paris'] },

  // Type de fournisseur
  { from: cardboard, text: 'je préfère des fabricants', companyType: 'Fabricant' },
  { from: furniture, text: 'montre-moi tous les types de fournisseurs', companyType: 'tous' },

  // Produits
  { from: cardboard, text: 'ajoute les palettes en bois', product: 'emballage carton, palette en bois' },
  { from: furniture, text: 'sans les chaises', product: 'meuble' },
  { from: wine, text: 'cherche plutôt de la bière', product: 'bière' },

  // Sites
  { from: cardboard, text: 'ajoute Kompass', sites: ['societe.com', 'kompass.com'] },
  { from: wine, text: 'pas sur Pappers', sites: ['societe.com'] },
  { from: furniture, text: 'cherche sur alibaba.com à la place', sites: ['alibaba.com'] },

  // Pays (les sites du nouveau pays remplacent ceux qui n'y existent pas)
  { from: wine, text: 'la même chose en Belgique', country: 'Belgique', places: [], sites: ['kbopub.economie.fgov.be'] },
  { from: chocolate, text: 'plutôt à Lille', country: 'France', places: ['Lille'], sites: ['societe.com'] },

  // Plusieurs changements
  { from: cardboard, text: 'des importateurs en Occitanie', companyType: 'Importateur', places: ['Occitanie'] },

  // Rien à changer, ou pays non couvert
  { from: cardboard, text: 'merci beaucoup', refused: true },
  { from: furniture, text: 'et en Italie ?', refused: true },

  // Phrases de contrôle
  { from: cardboard, text: 'remplace l\'Isère et le Rhône par la Gironde', places: ['Gironde (33)'], isControl: true },
  { from: wine, text: 'rajoute Marseille et Bordeaux', places: ['Lyon', 'Marseille', 'Bordeaux'], isControl: true },
  { from: chocolate, text: 'ajoute la province de Namur', places: ['Hainaut', 'Namur'], isControl: true },
  { from: furniture, text: 'cherche aussi des tables', product: 'meuble, chaise, table', isControl: true },
  { from: wine, text: 'enlève societe.com et mets europages', sites: ['pappers.fr', 'europages.fr'], isControl: true },
  { from: chocolate, text: 'des grossistes plutôt', companyType: 'Grossiste', isControl: true },
  { from: cardboard, text: 'regarde sur tous les sites', sites: ['societe.com', 'pappers.fr', 'pagesjaunes.fr', 'infogreffe.fr', 'europages.fr', 'kompass.com'], isControl: true },
  { from: furniture, text: 'c\'est parfait comme ça', refused: true, isControl: true }
];
