const state = {
  activeTab: "upload",
  result: null,
};

const sampleResume = `Avery Johnson
avery.johnson@email.com | +1 (555) 218-9044 | Seattle, WA

SUMMARY
Senior Machine Learning Engineer with 6 years of experience building production AI systems, RAG platforms, and analytics APIs.

EXPERIENCE
Senior ML Engineer | Northstar Analytics
Jan 2022 - Present
- Built a RAG assistant using LangChain, FAISS, OpenAI, and FastAPI for enterprise search
- Deployed Docker services on AWS Kubernetes and improved response latency by 38%
- Led model monitoring workflows with MLflow, Python, and PostgreSQL

Data Scientist | Bright Retail
Jun 2019 - Dec 2021
- Created demand forecasting models with PyTorch, XGBoost, Pandas, and Snowflake
- Built Power BI dashboards for executive reporting and weekly operations reviews

EDUCATION
M.S. Computer Science - University of Washington, 2019 | GPA: 3.8
B.S. Software Engineering - Arizona State University, 2017

SKILLS
Python, SQL, FastAPI, Docker, Kubernetes, AWS, PostgreSQL, PyTorch, LangChain, FAISS, OpenAI, MLflow, Power BI, Snowflake`;

const sampleJob = `We are hiring a Senior ML Engineer to build RAG applications and production AI APIs.
Required skills include Python, FastAPI, LangChain, FAISS, OpenAI, Docker, Kubernetes, AWS, PostgreSQL, MLflow, and strong SQL experience.`;

const elements = {
  tabs: document.querySelectorAll(".tab"),
  uploadMode: document.querySelector("#uploadForm"),
  textMode: document.querySelector("#textForm"),
  fileInput: document.querySelector("#resumeFile"),
  dropZone: document.querySelector(".drop-zone"),
  resumeText: document.querySelector("#resumeText"),
  jobDescription: document.querySelector("#jobDescription"),
  parseBtn: document.querySelector("#parseBtn"),
  sampleBtn: document.querySelector("#sampleBtn"),
  statusText: document.querySelector("#statusText"),
  candidateName: document.querySelector("#candidateName"),
  candidateMeta: document.querySelector("#candidateMeta"),
  profileScore: document.querySelector("#profileScore"),
  matchScore: document.querySelector("#matchScore"),
  skillsCount: document.querySelector("#skillsCount"),
  experienceCount: document.querySelector("#experienceCount"),
  educationCount: document.querySelector("#educationCount"),
  skillsList: document.querySelector("#skillsList"),
  categoryList: document.querySelector("#categoryList"),
  matchDetails: document.querySelector("#matchDetails"),
  experienceList: document.querySelector("#experienceList"),
  educationList: document.querySelector("#educationList"),
  downloadBtn: document.querySelector("#downloadBtn"),
};

function setStatus(message, isError = false) {
  elements.statusText.textContent = message;
  elements.statusText.style.color = isError ? "#c94d62" : "#66736d";
}

function setActiveTab(tab) {
  state.activeTab = tab;
  elements.tabs.forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tab);
  });
  elements.uploadMode.classList.toggle("active", tab === "upload");
  elements.textMode.classList.toggle("active", tab === "paste");
}

function safeText(value, fallback = "Not found") {
  return value && String(value).trim() ? value : fallback;
}

function categoryLabel(label) {
  return label.replaceAll("_", " ");
}

function renderChips(container, items, extraClass = "") {
  container.innerHTML = "";
  if (!items || !items.length) {
    container.className = "chips empty";
    container.textContent = "No matches found.";
    return;
  }
  container.className = "chips";
  items.forEach((item) => {
    const chip = document.createElement("span");
    chip.className = `chip ${extraClass}`.trim();
    chip.textContent = item;
    container.appendChild(chip);
  });
}

function renderResult(result) {
  state.result = result;
  const candidate = result.candidate || {};
  const meta = [candidate.email, candidate.phone, candidate.location].filter(Boolean).join(" | ");

  elements.candidateName.textContent = safeText(candidate.name, "Candidate profile");
  elements.candidateMeta.textContent = meta || "Contact details were not detected.";
  elements.profileScore.textContent = result.profile_strength?.score ?? 0;
  elements.matchScore.textContent = result.job_match?.overall_score ?? 0;
  elements.skillsCount.textContent = result.skills?.length ?? 0;
  elements.experienceCount.textContent = result.experience?.length ?? 0;
  elements.educationCount.textContent = result.education?.length ?? 0;

  renderChips(elements.skillsList, result.skills || []);

  elements.categoryList.innerHTML = "";
  Object.entries(result.skill_categories || {}).forEach(([category, skills]) => {
    const block = document.createElement("div");
    block.className = "category";
    block.innerHTML = `<strong>${categoryLabel(category)}</strong><div class="chips"></div>`;
    renderChips(block.querySelector(".chips"), skills);
    elements.categoryList.appendChild(block);
  });

  renderMatch(result.job_match);
  renderExperience(result.experience || []);
  renderEducation(result.education || []);
}

function renderMatch(match) {
  if (!match) {
    elements.matchDetails.className = "empty-state";
    elements.matchDetails.textContent = "Add a job description to compare requirements.";
    return;
  }

  elements.matchDetails.className = "";
  elements.matchDetails.innerHTML = `
    <div class="match-row"><span>Overall fit</span><strong>${match.overall_score}%</strong></div>
    <div class="match-row"><span>Required skills matched</span><strong>${match.skill_score}%</strong></div>
    <div class="match-row"><span>Keyword overlap</span><strong>${match.keyword_score}%</strong></div>
    <h3>Matched skills</h3>
    <div id="matchedSkills" class="chips"></div>
    <h3>Missing skills</h3>
    <div id="missingSkills" class="chips"></div>
  `;
  renderChips(document.querySelector("#matchedSkills"), match.matched_skills || []);
  renderChips(document.querySelector("#missingSkills"), match.missing_skills || [], "missing");
}

function renderExperience(items) {
  elements.experienceList.innerHTML = "";
  elements.experienceList.className = items.length ? "timeline" : "timeline empty-state";
  if (!items.length) {
    elements.experienceList.textContent = "Detected roles will appear here.";
    return;
  }

  items.forEach((role) => {
    const article = document.createElement("article");
    article.className = "role";
    const bullets = (role.description || []).map((item) => `<li>${item}</li>`).join("");
    article.innerHTML = `
      <h4>${safeText(role.title, "Role")}</h4>
      <p>${safeText(role.company, "Company")} ${role.duration ? `| ${role.duration}` : ""}</p>
      ${bullets ? `<ul>${bullets}</ul>` : ""}
    `;
    elements.experienceList.appendChild(article);
  });
}

function renderEducation(items) {
  elements.educationList.innerHTML = "";
  elements.educationList.className = items.length ? "education-list" : "education-list empty-state";
  if (!items.length) {
    elements.educationList.textContent = "Education details will appear here.";
    return;
  }

  items.forEach((education) => {
    const row = document.createElement("p");
    row.className = "education-line";
    row.textContent = `${safeText(education.degree, "Degree")} | ${safeText(education.institution, "Institution")}`;
    elements.educationList.appendChild(row);
  });
}

async function parseResume() {
  elements.parseBtn.disabled = true;
  setStatus("Analyzing resume...");

  try {
    let response;
    if (state.activeTab === "upload") {
      const file = elements.fileInput.files[0];
      if (!file) {
        throw new Error("Choose a resume file first.");
      }
      const formData = new FormData();
      formData.append("file", file);
      formData.append("job_description", elements.jobDescription.value);
      response = await fetch("/parse/file", { method: "POST", body: formData });
    } else {
      response = await fetch("/parse/text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: elements.resumeText.value,
          job_description: elements.jobDescription.value,
        }),
      });
    }

    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Resume analysis failed.");
    }
    renderResult(payload);
    setStatus("Analysis complete.");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    elements.parseBtn.disabled = false;
  }
}

function downloadJson() {
  if (!state.result) {
    setStatus("Analyze a resume before downloading JSON.", true);
    return;
  }
  const blob = new Blob([JSON.stringify(state.result, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "parsed-resume.json";
  link.click();
  URL.revokeObjectURL(url);
}

elements.tabs.forEach((tab) => tab.addEventListener("click", () => setActiveTab(tab.dataset.tab)));
elements.parseBtn.addEventListener("click", parseResume);
elements.downloadBtn.addEventListener("click", downloadJson);
elements.sampleBtn.addEventListener("click", () => {
  setActiveTab("paste");
  elements.resumeText.value = sampleResume;
  elements.jobDescription.value = sampleJob;
  setStatus("Sample resume loaded.");
});

["dragenter", "dragover"].forEach((eventName) => {
  elements.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    elements.dropZone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  elements.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    elements.dropZone.classList.remove("dragover");
  });
});

elements.dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  if (file) {
    elements.fileInput.files = event.dataTransfer.files;
    setStatus(`${file.name} selected.`);
  }
});

elements.fileInput.addEventListener("change", () => {
  const file = elements.fileInput.files[0];
  if (file) {
    setStatus(`${file.name} selected.`);
  }
});
