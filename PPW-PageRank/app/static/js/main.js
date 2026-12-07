/**
 * PPW-PageRank - Main Client-Side JavaScript
 * Integrated with Lenis (Smooth Scroll) & GSAP + ScrollTrigger
 */

document.addEventListener('DOMContentLoaded', function () {
    // =========================================================================
    // 1. Lenis Smooth Scroll & GSAP ScrollTrigger Integration
    // =========================================================================
    let lenis = null;

    function initLenisSmoothScroll() {
        if (typeof Lenis === 'undefined') return;

        // Respect user accessibility preference for reduced motion
        const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (prefersReducedMotion) return;

        lenis = new Lenis({
            duration: 1.15,
            easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
            orientation: 'vertical',
            gestureOrientation: 'vertical',
            smoothWheel: true,
            wheelMultiplier: 1.0,
            touchMultiplier: 1.5,
        });

        // Synchronize Lenis scroll events with GSAP ScrollTrigger
        if (typeof gsap !== 'undefined' && typeof ScrollTrigger !== 'undefined') {
            gsap.registerPlugin(ScrollTrigger);
            lenis.on('scroll', ScrollTrigger.update);
            gsap.ticker.add((time) => {
                lenis.raf(time * 1000);
            });
            gsap.ticker.lagSmoothing(0);
        } else {
            function raf(time) {
                lenis.raf(time);
                requestAnimationFrame(raf);
            }
            requestAnimationFrame(raf);
        }
    }

    // =========================================================================
    // 2. GSAP + ScrollTrigger: Judul Muncul Per Kata Saat Discroll
    // =========================================================================
    function splitTextNodesIntoWords(element) {
        if (element.dataset.wordSplitDone) return [];
        element.dataset.wordSplitDone = 'true';

        const wordSpans = [];
        const childNodes = Array.from(element.childNodes);

        childNodes.forEach((node) => {
            if (node.nodeType === Node.TEXT_NODE) {
                const text = node.textContent;
                if (!text || !text.trim()) return;

                // Split by spaces preserving word boundaries
                const words = text.trim().split(/\s+/);
                const fragment = document.createDocumentFragment();

                words.forEach((word) => {
                    const wrapper = document.createElement('span');
                    wrapper.className = 'word-wrapper';

                    const span = document.createElement('span');
                    span.className = 'word-span';
                    span.textContent = word;

                    wrapper.appendChild(span);
                    fragment.appendChild(wrapper);
                    wordSpans.push(span);
                });

                node.parentNode.replaceChild(fragment, node);
            } else if (node.nodeType === Node.ELEMENT_NODE) {
                // If it's an icon or decorative badge, animate it gracefully as well
                const tagName = node.tagName.toLowerCase();
                if (tagName === 'i' || node.classList.contains('badge') || node.classList.contains('shrink-0')) {
                    node.classList.add('word-span');
                    wordSpans.push(node);
                } else if (!node.classList.contains('no-split')) {
                    const nested = splitTextNodesIntoWords(node);
                    wordSpans.push(...nested);
                }
            }
        });

        return wordSpans;
    }

    function initWordRevealAnimation() {
        if (typeof gsap === 'undefined' || typeof ScrollTrigger === 'undefined') return;

        // Target titles: page header title, subtitle, section headings (h1, h2)
        const headings = document.querySelectorAll(
            '.page-title, .page-subtitle, h1:not(.no-reveal), h2:not(.no-reveal), .reveal-words'
        );

        headings.forEach((heading) => {
            const words = splitTextNodesIntoWords(heading);
            if (!words.length) return;

            gsap.from(words, {
                scrollTrigger: {
                    trigger: heading,
                    start: 'top 93%',
                    toggleActions: 'play none none none',
                    once: true,
                },
                y: '115%',
                opacity: 0,
                rotateZ: 2,
                duration: 0.55,
                stagger: 0.035,
                ease: 'power3.out',
                clearProps: 'transform,opacity',
            });
        });
    }

    // =========================================================================
    // 3. Animasi Masuk Card (Staggered Entrance Animation)
    // =========================================================================
    function initCardEntranceAnimation() {
        if (typeof gsap === 'undefined' || typeof ScrollTrigger === 'undefined') return;

        // Target card containers
        const cards = document.querySelectorAll(
            '.stat-card, .card-custom, main .bg-white.rounded-xl, .grid > div[class*="rounded-xl"]'
        );

        cards.forEach((card, index) => {
            if (card.dataset.entranceDone) return;
            card.dataset.entranceDone = 'true';
            card.classList.add('transition-card-hover');

            gsap.from(card, {
                scrollTrigger: {
                    trigger: card,
                    start: 'top 95%',
                    toggleActions: 'play none none none',
                    once: true,
                },
                y: 28,
                opacity: 0,
                scale: 0.985,
                duration: 0.6,
                delay: (index % 4) * 0.07, // Stagger elements in grid rows
                ease: 'power2.out',
                clearProps: 'transform,opacity', // Clear so CSS hover works smoothly
            });
        });
    }

    // Initialize Animations
    initLenisSmoothScroll();
    initWordRevealAnimation();
    initCardEntranceAnimation();

    // Recompute triggers when window finishes full asset load
    window.addEventListener('load', function () {
        if (typeof ScrollTrigger !== 'undefined') {
            ScrollTrigger.refresh();
        }
    });

    // =========================================================================
    // 4. Sidebar Toggle Logic
    // =========================================================================
    const sidebarToggleBtn = document.getElementById('sidebar-toggle');
    const sidebarBackdrop = document.getElementById('sidebar-backdrop');

    // Check saved desktop preference
    const isDesktop = window.innerWidth >= 992;
    const savedCollapsed = localStorage.getItem('ppw_sidebar_collapsed') === 'true';
    if (isDesktop && savedCollapsed) {
        document.body.classList.add('sidebar-collapsed');
    }

    if (sidebarToggleBtn) {
        sidebarToggleBtn.addEventListener('click', function () {
            if (window.innerWidth >= 992) {
                // Desktop collapse toggle
                document.body.classList.toggle('sidebar-collapsed');
                const isCollapsed = document.body.classList.contains('sidebar-collapsed');
                localStorage.setItem('ppw_sidebar_collapsed', isCollapsed);
            } else {
                // Mobile drawer toggle
                document.body.classList.toggle('sidebar-open');
            }

            // Refresh ScrollTrigger positions after layout shift
            if (typeof ScrollTrigger !== 'undefined') {
                setTimeout(() => ScrollTrigger.refresh(), 320);
            }
        });
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener('click', function () {
            document.body.classList.remove('sidebar-open');
        });
    }

    // =========================================================================
    // 5. Bootstrap Tooltips & Auto-dismiss Flash Alerts
    // =========================================================================
    if (typeof bootstrap !== 'undefined' && bootstrap.Tooltip) {
        const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    }

    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            if (typeof bootstrap !== 'undefined' && bootstrap.Alert) {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            }
        }, 6000);
    });

    // =========================================================================
    // 6. Crawling Form Submit Spinner & Reset Button
    // =========================================================================
    const btnResetCrawl = document.getElementById('btn-reset-crawl');
    const crawlForm = document.getElementById('form-crawling');
    const btnSubmitCrawl = document.getElementById('btn-submit-crawl');

    if (btnResetCrawl && crawlForm) {
        btnResetCrawl.addEventListener('click', function () {
            crawlForm.reset();
            const inputUrl = document.getElementById('start_url');
            const inputMax = document.getElementById('max_pages');
            if (inputUrl) inputUrl.value = 'https://trunojoyo.ac.id/';
            if (inputMax) inputMax.value = '300';
        });
    }

    // =========================================================================
    // 7. Tahap Notice Modal / Action Interceptor
    // =========================================================================
    const crawlStartNoticeModal = document.getElementById('crawlStageNoticeModal');
    if (crawlStartNoticeModal && typeof bootstrap !== 'undefined') {
        const modal = new bootstrap.Modal(crawlStartNoticeModal);
        const triggerBtns = document.querySelectorAll('.trigger-stage-notice');
        triggerBtns.forEach(btn => {
            btn.addEventListener('click', function (e) {
                e.preventDefault();
                modal.show();
            });
        });
    }
});
