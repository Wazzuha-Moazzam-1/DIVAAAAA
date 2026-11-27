(() => {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (value, min = 0, max = 1) => Math.min(max, Math.max(min, value));

  const revealItems = document.querySelectorAll('.reveal');
  if (reducedMotion || !('IntersectionObserver' in window)) {
    revealItems.forEach((item) => item.classList.add('is-visible'));
  } else {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.2 });
    revealItems.forEach((item) => observer.observe(item));
  }

  const kineticCopy = document.querySelector('[data-ink]');
  if (kineticCopy) {
    const words = kineticCopy.textContent.trim().split(/\s+/);
    kineticCopy.replaceChildren(...words.flatMap((word, index) => {
      const span = document.createElement('span');
      span.className = 'kinetic-word';
      span.textContent = word;
      return index === words.length - 1 ? [span] : [span, document.createTextNode(' ')];
    }));
  }

  if (reducedMotion) {
    document.querySelectorAll('.kinetic-word').forEach((word) => word.classList.add('is-ink'));
    return;
  }

  const hero = document.querySelector('.hero');
  const students = [...document.querySelectorAll('.student')];
  const manifesto = document.querySelector('.manifesto');
  const kineticWords = [...document.querySelectorAll('.kinetic-word')];
  let framePending = false;
  let stopWalkingTimer;
  let previousScrollY = window.scrollY;

  function renderScrollMotion() {
    const scrollDelta = Math.abs(window.scrollY - previousScrollY);
    previousScrollY = window.scrollY;

    if (hero && students.length) {
      const rect = hero.getBoundingClientRect();
      const progress = clamp(-rect.top / Math.max(rect.height * 0.78, 1));
      students.forEach((student, index) => {
        const direction = index === 0 ? 1 : -1;
        const distance = window.innerWidth < 620 ? 78 : 150;
        student.style.setProperty('--walk-x', `${direction * progress * distance}px`);
        student.style.setProperty('--walk-y', `${-Math.sin(progress * Math.PI) * 15}px`);
        if (scrollDelta > 0.5 && rect.bottom > 0) student.classList.add('is-walking');
      });
      window.clearTimeout(stopWalkingTimer);
      stopWalkingTimer = window.setTimeout(() => students.forEach((student) => student.classList.remove('is-walking')), 150);
    }

    if (manifesto && kineticWords.length) {
      const rect = manifesto.getBoundingClientRect();
      const travel = Math.max(rect.height - window.innerHeight, 1);
      const progress = clamp(-rect.top / travel);
      const activeCount = Math.round(progress * (kineticWords.length + 3));
      kineticWords.forEach((word, index) => {
        word.classList.toggle('is-ink', index < activeCount);
        word.classList.toggle('is-orange', index === activeCount - 1 && progress < 0.97);
      });
      manifesto.classList.toggle('is-active', progress > 0.18);
    }

    framePending = false;
  }

  function requestRender() {
    if (!framePending) {
      framePending = true;
      window.requestAnimationFrame(renderScrollMotion);
    }
  }

  window.addEventListener('scroll', requestRender, { passive: true });
  window.addEventListener('resize', requestRender);
  renderScrollMotion();
})();
