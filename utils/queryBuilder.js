export function buildQuery({
  product,
  companyType,
  platforms,
  customPlatform,
  precision,
  country,
  selectedLocations,
  currentLocationType,
  companyKeywords,
  cleanDepartmentName
}) {
  if (!product) throw new Error("Produit obligatoire");
  const sites = platforms.map(platform => platform === 'custom' ? customPlatform : platform);
  if (sites.length === 0 || sites.includes('')) throw new Error("Site obligatoire");

  // Plusieurs sites = (site:a OR site:b) : une seule recherche Google les couvre tous
  const siteParts = sites.map(site => `site:${site}`);
  let queryParts = [siteParts.length > 1 ? `(${siteParts.join(' OR ')})` : siteParts[0]];
  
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

  // LOCALISATION
  if (selectedLocations.size > 0) {
    // Utiliser les régions, départements ou villes sélectionnés
    const locations = Array.from(selectedLocations).map(location => {
      // "Rhône (69)" -> "Rhône", "Lyon (69)" -> "Lyon"
      const hasCode = ['department', 'commune'].includes(currentLocationType);
      const clean = hasCode ? cleanDepartmentName(location) : location;
      return `"${clean.replace(/"/g, '')}"`;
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
