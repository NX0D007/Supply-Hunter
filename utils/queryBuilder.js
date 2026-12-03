export function buildQuery({
  product,
  companyType,
  platform,
  customPlatform,
  precision,
  country,
  commune,
  selectedLocations,
  currentLocationType,
  companyKeywords,
  cleanDepartmentName
}) {
  if (!product) throw new Error("Produit obligatoire");
  const finalPlatform = platform === 'custom' ? customPlatform : platform;
  if (platform === 'custom' && !finalPlatform) throw new Error("Plateforme obligatoire");

  let queryParts = [`site:${finalPlatform}`];
  
  // DICTIONNAIRE DE SECOURS
  const backupKeywords = {
    'Fabricant': 'fabricant',
    'Producteur': 'producteur',
    'Grossiste': 'grossiste', 
    'Distributeur': 'distributeur',
    'Importateur': 'importateur',
    'Détaillant': 'détaillant',
    'Négociant': 'négociant'
  };
  
  const userCompanyKeyword = companyKeywords[companyType] || backupKeywords[companyType] || '';
  
  // MODE LARGE
  if (precision === 'large') {
    const allKeywords = [userCompanyKeyword];
    
    // AJOUTE TOUS LES AUTRES TYPES SAUF Détaillant et SAUF celui choisi
    Object.entries(backupKeywords).forEach(([type, keyword]) => {
      if (type !== companyType && type !== 'Détaillant') {
        allKeywords.push(keyword);
      }
    });
    
    queryParts.push(`(${allKeywords.join(' OR ')})`);
    
  } else {
    // MODE SOUPLE
    if (userCompanyKeyword) {
      queryParts.push(userCompanyKeyword);
    }
  }
  
  // PRODUIT (+ synonymes séparés par des virgules)
  queryParts.push(buildProductPart(product));

  // LOCALISATION - Gérer les 3 cas
  if (currentLocationType === 'commune') {
    // Utiliser la commune tapée
    if (commune) queryParts.push(commune);
  } else if (selectedLocations.size > 0) {
    // Utiliser régions/départements sélectionnés
    const locations = Array.from(selectedLocations).map(location => {
      const clean = currentLocationType === 'department' ? cleanDepartmentName(location) : location;
      return `"${clean}"`;
    });
    // Plusieurs lieux = "A" OR "B" (sinon Google exige tous les lieux en même temps)
    queryParts.push(locations.length > 1 ? `(${locations.join(' OR ')})` : locations[0]);
  } else {
    // Fallback: utiliser le pays
    queryParts.push(country);
  }

  return queryParts.join(' ');
}

// SYNONYMES PRODUIT
// "tournevis, visseuse, embout" -> (tournevis OR visseuse OR embout)
// Un seul produit = comportement d'origine, rien ne change.
// Un terme à plusieurs mots passe entre guillemets pour rester groupé.
function buildProductPart(product) {
  const terms = product
    .split(',')
    .map(term => term.trim())
    .filter(Boolean);

  if (terms.length === 0) throw new Error("Produit obligatoire");
  if (terms.length === 1) return terms[0];

  const quoted = terms.map(term => term.includes(' ') ? `"${term}"` : term);
  return `(${quoted.join(' OR ')})`;
}
