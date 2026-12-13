function setStatus(message, type = '') {
  const statusEl = document.getElementById('global-status');
  statusEl.className = type ? `status ${type}` : 'status';
  statusEl.textContent = message;
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

async function requestJson(url, options) {
  const response = await fetch(url, options);
  const contentType = response.headers.get('content-type') || '';
  const payload = contentType.includes('application/json')
    ? await response.json()
    : { message: await response.text() };

  if (!response.ok) {
    throw new Error(payload.message || payload.detail || 'Request failed.');
  }

  return payload;
}

function setActiveAction(actionId) {
  document.querySelectorAll('.toolbar-button').forEach((button) => {
    button.classList.toggle('active', button.id === actionId);
  });
}

async function loadForm(shouldHighlight = false) {
  try {
    setStatus('Loading form...', '');
    const response = await fetch('/form');
    if (!response.ok) {
      throw new Error('Unable to load the form.');
    }

    const html = await response.text();
    document.getElementById('form-area').innerHTML = html;

    const form = document.getElementById('profile-form');
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      await submitForm(form);
    });

    if (shouldHighlight) {
      setActiveAction('action-load-form');
    }

    setStatus('Form loaded successfully.', 'success');
  } catch (error) {
    setStatus(error.message, 'warning');
  }
}

async function submitForm(form) {
  try {
    setStatus('Saving input data...', '');
    const formData = new FormData(form);
    const result = await requestJson('/submit', {
      method: 'POST',
      body: formData
    });
    setStatus(result.message, 'success');
    await loadInputData();
  } catch (error) {
    setStatus(error.message, 'warning');
  }
}

function renderInputData(data) {
  const pets = (data.pets && data.pets.length) ? data.pets.join(', ') : 'None selected';
  const questionEntries = Object.entries(data.question_scores || {})
    .map(([key, value]) => `
      <div class="info-card">
        <strong>${escapeHtml((data.question_prompts || {})[key] || key)}</strong>
        <span class="pill">Score ${escapeHtml(value)}</span>
      </div>
    `)
    .join('');

  document.getElementById('input-area').innerHTML = `
    <div class="summary-grid">
      <div class="info-card"><strong>Name</strong>${escapeHtml(data.name)}</div>
      <div class="info-card"><strong>Gender</strong>${escapeHtml(data.gender)}</div>
      <div class="info-card"><strong>Birth Year</strong>${escapeHtml(data.birthyear)}</div>
      <div class="info-card"><strong>Estimated Age</strong>${escapeHtml(data.age_estimate)}</div>
      <div class="info-card"><strong>Birthplace</strong>${escapeHtml(data.birthplace)}</div>
      <div class="info-card"><strong>Residence</strong>${escapeHtml(data.residence)}</div>
      <div class="info-card"><strong>Preferred Job</strong>${escapeHtml(data.job_label)}</div>
      <div class="info-card"><strong>Pets</strong>${escapeHtml(pets)}</div>
      <div class="info-card"><strong>Submitted At</strong>${escapeHtml(data.submitted_at)}</div>
      <div class="info-card"><strong>Comment</strong>${escapeHtml(data.message || 'No comment')}</div>
    </div>
    <div class="trait-grid">${questionEntries}</div>
  `;
}

async function loadInputData(shouldHighlight = false) {
  try {
    setStatus('Loading saved input...', '');
    const data = await requestJson('/view/input');
    renderInputData(data);
    if (shouldHighlight) {
      setActiveAction('action-view-input');
    }
    setStatus('Saved input data loaded.', 'success');
  } catch (error) {
    document.getElementById('input-area').innerHTML = `<p class="empty">${escapeHtml(error.message)}</p>`;
    setStatus(error.message, 'warning');
  }
}

async function analyzeProfile(shouldHighlight = false) {
  try {
    setStatus('Running analysis — this may take a moment...', '');
    const result = await requestJson('/analyze', {
      method: 'POST'
    });
    if (shouldHighlight) {
      setActiveAction('action-analyze');
    }
    setStatus(result.message, 'success');
    await loadProfileData(false);
  } catch (error) {
    setStatus(error.message, 'warning');
  }
}

function renderProfileData(data) {
  const traitCards = (data.trait_insights || []).map((item) => `
    <div class="trait-card">
      <strong>${escapeHtml(item.label)}</strong>
      <span class="pill">${escapeHtml(item.level)} · ${escapeHtml(item.score)}</span>
      <p>${escapeHtml(item.insight)}</p>
    </div>
  `).join('');

  const petImages = (data.pet_images || []).length
    ? `
      <div class="image-grid">
        ${data.pet_images.map((item) => `
          <div class="image-card">
            <strong>${escapeHtml(item.label)}</strong>
            <img class="pet-image" src="${escapeHtml(item.image_path)}" alt="${escapeHtml(item.label)}">
          </div>
        `).join('')}
      </div>
    `
    : '<p class="empty">No pet images were generated because no pets were selected or image download failed.</p>';

  document.getElementById('profile-area').innerHTML = `
    <div class="summary-grid">
      <div class="info-card"><strong>Name</strong>${escapeHtml(data.name)}</div>
      <div class="info-card"><strong>Generated At</strong>${escapeHtml(data.generated_at)}</div>
      <div class="info-card"><strong>Career Verdict</strong>${escapeHtml(data.career_assessment.verdict)}</div>
      <div class="info-card"><strong>Suitability Score</strong>${escapeHtml(data.career_assessment.score)} / 100</div>
    </div>

    <div class="movie-card">
      <strong>Profile Summary</strong>
      <p>${escapeHtml(data.profile_summary)}</p>
      <strong>Career Assessment</strong>
      <p>${escapeHtml(data.career_assessment.summary)}</p>
      <strong>Comment Analysis</strong>
      <p>${escapeHtml(data.message_analysis)}</p>
    </div>

    <div class="trait-grid">${traitCards}</div>

    <div class="movie-card">
      <strong>Recommended Movie</strong>
      <p><span class="pill">${escapeHtml(data.recommended_movie.title)}</span></p>
      ${data.recommended_movie.poster && data.recommended_movie.poster !== 'N/A'
        ? `<img class="movie-poster" src="${escapeHtml(data.recommended_movie.poster)}" alt="${escapeHtml(data.recommended_movie.title)}">`
        : ''}
      <p><strong>Year:</strong> ${escapeHtml(data.recommended_movie.year)}</p>
      <p><strong>Genre:</strong> ${escapeHtml(data.recommended_movie.genre)}</p>
      <p><strong>Plot:</strong> ${escapeHtml(data.recommended_movie.plot)}</p>
    </div>

    <div class="movie-card">
      <strong>Pet Gallery</strong>
      ${petImages}
    </div>
  `;
}

async function loadProfileData(shouldHighlight = false) {
  try {
    setStatus('Loading profile...', '');
    const data = await requestJson('/view/profile');
    renderProfileData(data);
    if (shouldHighlight) {
      setActiveAction('action-view-profile');
    }
    setStatus('Psychological profile loaded.', 'success');
  } catch (error) {
    document.getElementById('profile-area').innerHTML = `<p class="empty">${escapeHtml(error.message)}</p>`;
    setStatus(error.message, 'warning');
  }
}

loadForm();
