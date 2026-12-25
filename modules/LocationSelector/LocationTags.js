export function updateTags(tagsContainer, selectedLocations, renderCheckboxes, searchInput) {
  tagsContainer.innerHTML = '';
  selectedLocations.forEach(location => {
    const tag = document.createElement('div');
    tag.className = 'region-tag';
    tag.textContent = location; // textContent : une ville peut être tapée librement

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'tag-close';
    closeBtn.textContent = '×';
    closeBtn.setAttribute('aria-label', `Retirer ${location}`);
    closeBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      selectedLocations.delete(location);
      const refreshTags = () => updateTags(tagsContainer, selectedLocations, renderCheckboxes, searchInput);
      refreshTags();
      renderCheckboxes(searchInput.parentNode.querySelector('.checkbox-container'), searchInput.value, selectedLocations, refreshTags, searchInput);
    });

    tag.appendChild(closeBtn);
    tagsContainer.appendChild(tag);
  });
}
