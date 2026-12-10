(() => {
  "use strict";

  const TRANSLATIONS = {
    "skip-link": {
      en: "Skip to content",
      zh: "跳至正文",
    },
    "mbti": {
      en: `<a href="https://www.16personalities.com/intj-personality">MBTI · INTJ-A</a>`,
      zh: `<a href="https://www.16personalities.com/intj-personality">MBTI · INTJ-A</a>`,
    },
    "thesis-1": {
      en: "I am a PhD student at NJU &amp; CASIA.",
      zh: "我是南京大学与中国科学院自动化研究所联合培养的博士研究生。",
    },
    "thesis-2": {
      en: "I study embodied agents.",
      zh: "我研究具身智能体。",
    },
    "thesis-3": {
      en: "My long-term goal is to build a simple and general-purpose agent for home robots.",
      zh: "我的长期目标是为家庭机器人构建简单且通用的智能体。",
    },
    "bio-1": {
      en: `Hi! I am a third-year Ph.D. student in Computer Science and Engineering at <a href="https://www.nju.edu.cn/en/">Nanjing University</a> and the <a href="https://english.ia.cas.cn/">Institute of Automation, Chinese Academy of Sciences</a>, jointly supervised by <a href="https://cs.nju.edu.cn/huojing/">Jing Huo</a> and <a href="https://people.ucas.ac.cn/~yifanzhang">Yifan Zhang</a>. I received my M.Eng. degree in Control Science and Engineering from Nanjing University, where I was advised by <a href="https://heyuanmingong.github.io/">Zhi Wang</a> and <a href="https://ra.nju.edu.cn/szll/zzjs/20251120/i352846.html">Chunlin Chen</a>. I am also closely working with <a href="https://jayceeshi.github.io/">Jieqi Shi</a> and <a href="https://chenzixuan99.github.io/homepage/">Zixuan Chen</a>.`,
      zh: `Hi！我是<a href="https://www.nju.edu.cn/en/">南京大学</a>与<a href="https://english.ia.cas.cn/">中国科学院自动化研究所</a>联合培养的计算机科学与技术专业三年级博士研究生，由<a href="https://cs.nju.edu.cn/huojing/">霍静</a>和<a href="https://people.ucas.ac.cn/~yifanzhang">张一帆</a>共同指导。我在南京大学获得控制科学与工程专业硕士学位，导师为<a href="https://heyuanmingong.github.io/">王志</a>和<a href="https://ra.nju.edu.cn/szll/zzjs/20251120/i352846.html">陈春林</a>。我还与 <a href="https://jayceeshi.github.io/">史桀绮</a>、<a href="https://chenzixuan99.github.io/homepage/">陈子璇</a> 密切合作。`,
    },
    "bio-2": {
      en: `My current research focuses on embodied navigation and mobile manipulation. I am open to academic discussions and collaborations. Feel free to email me at <a href="mailto:skyhyding@gmail.com">skyhyding@gmail.com</a>.`,
      zh: `我目前的研究聚焦于具身导航和移动操作。欢迎学术交流与合作，您可以通过 <a href="mailto:skyhyding@gmail.com">skyhyding@gmail.com</a> 联系我。`,
    },
    "contact-email": {
      en: "Email",
      zh: "邮箱",
    },
    "contact-scholar": {
      en: "Google Scholar",
      zh: "谷歌学术",
    },
    "contact-skills": {
      en: "Skills",
      zh: "技能",
    },
    "contact-lavira": {
      en: "LaViRA × RSI",
      zh: "LaViRA × RSI",
    },
    "lavira-kicker": {
      en: "Training-Free Embodied Decision Software",
      zh: "免训练具身决策软件",
    },
    "lavira-lead": {
      en: `Training-free Language–Vision–Robot Action pipeline running zero-shot across <strong>6 robot types</strong> and phone GUIs, with RSI evolving skill code from simulation—<strong>0 weight updates</strong>.`,
      zh: `免训练「语言—视觉—动作」三层决策框架，零样本运行于 <strong>6 类真机</strong>与手机 GUI，配合 RSI 从仿真演进技能代码，全程 <strong>0 次权重更新</strong>。`,
    },
    "lavira-cta-main": {
      en: "Explore Project Page · 41+ Real-Robot Demos →",
      zh: "进入项目全景 · 41+ 真机演示 →",
    },
    "lavira-cta-sim": {
      en: "Play City Embodied Sim ↗",
      zh: "在线试玩城市具身仿真 ↗",
    },
    "lavira-svg-title": {
      en: "LaViRA three-layer decision data flow",
      zh: "LaViRA 三层决策数据流",
    },
    "lavira-svg-desc": {
      en: "The instruction and camera image enter the language layer, which passes to-dos to the vision layer; the vision layer boxes the target and hands it to the action layer, which drives the robot. Execution results feed back to the language layer. The action layer's skill code lives in a skill library and is improved by a coding agent after testing.",
      zh: "指令和相机画面进入语言层，语言层输出待办事项给视觉层，视觉层框出目标交给动作层，动作层驱动机器人执行；执行结果作为反馈回到语言层。动作层的技能代码存放在技能库，由编程智能体测试后改进。",
    },
    "pipe-cam": {
      en: "camera image",
      zh: "相机画面",
    },
    "pipe-e1": {
      en: "task",
      zh: "任务",
    },
    "pipe-e2": {
      en: "to-dos",
      zh: "待办",
    },
    "pipe-e3": {
      en: "boxes",
      zh: "目标框",
    },
    "pipe-e4": {
      en: "action",
      zh: "动作",
    },
    "pipe-fb": {
      en: "Execution feedback · replayable text log · re-plan on failure",
      zh: "执行结果 · 文字日志可回放 · 出错就重新规划",
    },
    "pipe-fb-v": {
      en: "Feedback · log replay · re-plan",
      zh: "执行结果 · 日志回放 · 重新规划",
    },
    "pipe-call": {
      en: "call",
      zh: "调用",
    },
    "pipe-upd": {
      en: "update",
      zh: "更新",
    },
    "pipe-in-t": {
      en: "Task + image",
      zh: "指令 + 画面",
    },
    "pipe-in-s1": {
      en: "One-sentence task",
      zh: "一句话任务",
    },
    "pipe-in-s2": {
      en: "Camera images",
      zh: "相机图像",
    },
    "pipe-la-t": {
      en: "Language",
      zh: "语言层",
    },
    "pipe-la-s1": {
      en: "Splits task into to-dos",
      zh: "把指令拆成待办事项",
    },
    "pipe-la-s2": {
      en: "Re-plans on failure",
      zh: "失败时重新规划",
    },
    "pipe-va-t": {
      en: "Vision",
      zh: "视觉层",
    },
    "pipe-va-s1": {
      en: "Boxes the target",
      zh: "在画面里框出",
    },
    "pipe-va-s2": {
      en: "and free space",
      zh: "目标和通路",
    },
    "pipe-ra-t": {
      en: "Action",
      zh: "动作层",
    },
    "pipe-ra-s1": {
      en: "Nav: motion control",
      zh: "导航：运动控制",
    },
    "pipe-ra-s2": {
      en: "Manip: skill code",
      zh: "操作：技能代码",
    },
    "pipe-out-t": {
      en: "Robot",
      zh: "机器人执行",
    },
    "pipe-out-s1": {
      en: "Humanoid · quadruped",
      zh: "人形 · 四足",
    },
    "pipe-out-s2": {
      en: "Drone · arms · GUI",
      zh: "无人机 · 机械臂",
    },
    "pipe-sk-t": {
      en: "Skill library · readable code",
      zh: "技能库 · 可读代码",
    },
    "pipe-sk-s1": {
      en: "Coding agent edits code → tests",
      zh: "编程智能体改代码 → 测试",
    },
    "pipe-sk-s2": {
      en: "Kept only if success rate rises",
      zh: "成功率提高才保留",
    },
    "pipe-sk-s3": {
      en: "RSI: the improver improves itself",
      zh: "RSI：改进器改进自己",
    },
    "pipe-sk-v-t": {
      en: "Skill library · code",
      zh: "技能库 · 可读代码",
    },
    "pipe-sk-v-s1": {
      en: "Edit code → test",
      zh: "改代码 → 测试",
    },
    "pipe-sk-v-s2": {
      en: "Keep if better",
      zh: "提高才保留",
    },
    "pipe-sk-v-s3": {
      en: "RSI: self-improvement",
      zh: "RSI 改进自己",
    },
    "lavira-diagram-cap": {
      en: "Data flows layer by layer: language outputs to-dos, vision outputs target boxes, action outputs motion commands or skill code; green dashes show execution feedback.",
      zh: "数据逐层传递：语言层出待办，视觉层出目标框，动作层出运动指令或技能代码；绿色虚线是执行反馈。",
    },
    "stat-plat-u": {
      en: "types",
      zh: "类",
    },
    "stat-plat-l": {
      en: "Real robots: humanoid, quadruped, drone, wheeled, tabletop",
      zh: "真机：人形、四足、无人机、轮式双臂、桌面单/双臂",
    },
    "stat-nav-u": {
      en: "benchmarks",
      zh: "项",
    },
    "stat-nav-l": {
      en: "Navigation benchmarks, best training-free method on all",
      zh: "导航评测，均为免训练方法第一",
    },
    "stat-manip-l": {
      en: "LIBERO-PRO 8-cell &amp; RoboSuite unseen seeds",
      zh: "LIBERO-PRO 8 项与 RoboSuite 未见种子",
    },
    "stat-wt-u": {
      en: "updates",
      zh: "次",
    },
    "stat-wt-l": {
      en: "Model weight updates (41+ tabletop demos zero-shot)",
      zh: "模型权重更新（含 41+ 真实桌面操作零训练直出）",
    },
    "teaser-nav-k": {
      en: "Uni-LaViRA · Embodied Navigation",
      zh: "Uni-LaViRA · 具身导航",
    },
    "teaser-nav-t": {
      en: "Language–Vision–Robot Action Translation",
      zh: "语言—视觉—机器人动作翻译",
    },
    "teaser-nav-d": {
      en: "Training-free SOTA across 6 navigation benchmarks and 4 real robots.",
      zh: "在六项国际公开基准达免训练 SOTA，并在四类真机统一运行。",
    },
    "teaser-manip-k": {
      en: "Ultra-LaViRA · Manipulation &amp; RSI",
      zh: "Ultra-LaViRA · 操作与 RSI 自改进",
    },
    "teaser-manip-d": {
      en: "Two-stage RSI skill library across 5 benchmarks and 6 real robots.",
      zh: "两阶段 RSI 技能库横跨 5 个仿真基准并零样本运行于 6 台实体机器人。",
    },
    "skills-home": {
      en: "Hongyu Ding",
      zh: "丁泓宇",
    },
    "skills-title": {
      en: "Skills",
      zh: "技能",
    },
    "skills-lede": {
      en: "Instruction skills I keep for research, engineering, and writing. Each page is the SKILL.md I actually use.",
      zh: "我在研究、工程和写作中实际使用的 instruction skill。每一页都是对应的 SKILL.md。",
    },
    "heading-activities": {
      en: "Recent Activities",
      zh: "近期动态",
    },
    "date-news-1": {
      en: "Oct 14, 2026",
      zh: "2026年10月14日",
    },
    "news-1": {
      en: `Our multi-agent multi-modal multi-object navigation benchmark, <strong><a href="https://robo-lavira.github.io/hm3d-m3/">HM3D-M³</a></strong>, was released and open-sourced.`,
      zh: `我们的多智能体、多模态、多目标导航基准 <strong><a href="https://robo-lavira.github.io/hm3d-m3/">HM3D-M³</a></strong> 已发布并开源。`,
    },
    "date-news-2": {
      en: "Jun 1, 2026",
      zh: "2026年6月1日",
    },
    "date-news-3": {
      en: "May 26, 2026",
      zh: "2026年5月26日",
    },
    "date-news-4": {
      en: "Jan 31, 2026",
      zh: "2026年1月31日",
    },
    "date-news-5": {
      en: "Oct 22, 2025",
      zh: "2025年10月22日",
    },
    "news-2": {
      en: `<strong><a href="https://jia-handsome.github.io/v-Dreamer/">V-Dreamer</a></strong> received the <strong>Best Paper Award</strong> at the <a href="https://awesomedigitaltwin.github.io/2026_ICRA.html">ICRA 2026 Workshop on Generative Digital Twins for Real2Sim and Sim2Real Transfer</a>! Congrats to Songjia!`,
      zh: `<strong><a href="https://jia-handsome.github.io/v-Dreamer/">V-Dreamer</a></strong> 获得 <a href="https://awesomedigitaltwin.github.io/2026_ICRA.html">ICRA 2026 Workshop on Generative Digital Twins for Real2Sim and Sim2Real Transfer</a> <strong>最佳论文奖</strong>！祝贺 Songjia！`,
    },
    "news-3": {
      en: `Our latest work on unified embodied navigation, <strong><a href="https://xetroubadour.github.io/Uni-LaViRA/">Uni-LaViRA</a></strong>, was released and open-sourced.`,
      zh: `我们关于统一具身导航的最新工作 <strong><a href="https://xetroubadour.github.io/Uni-LaViRA/">Uni-LaViRA</a></strong> 已发布并开源。`,
    },
    "news-4": {
      en: `<strong><a href="https://robo-lavira.github.io/lavira-zs-vln/">LaViRA</a></strong> was accepted to <strong>ICRA 2026</strong>! Congrats to Team LaViRA!`,
      zh: `<strong><a href="https://robo-lavira.github.io/lavira-zs-vln/">LaViRA</a></strong> 已被 <strong>ICRA 2026</strong> 接收！祝贺 LaViRA 团队！`,
    },
    "news-5": {
      en: `Our zero-shot vision-language navigation work, <strong><a href="https://robo-lavira.github.io/lavira-zs-vln/">LaViRA</a></strong>, was released and open-sourced.`,
      zh: `我们的零样本视觉语言导航工作 <strong><a href="https://robo-lavira.github.io/lavira-zs-vln/">LaViRA</a></strong> 已发布并开源。`,
    },
    "heading-publications": {
      en: "Selected Publications",
      zh: "代表性论文",
    },
    "status-hm3d-m3": {
      en: "arXiv · 2026",
      zh: "arXiv · 2026",
    },
    "summary-hm3d-m3": {
      en: "A multi-agent, multi-modal, multi-object goal navigation benchmark on HM3D, with 1,000 validation episodes, two complementary baselines, and a real-world three-robot deployment.",
      zh: "基于 HM3D 的多智能体、多模态、多目标导航基准，包含 1,000 个验证回合、两个互补基线，以及三机器人真实场景部署。",
    },
    "status-uni-lavira": {
      en: "arXiv · 2026",
      zh: "arXiv · 2026",
    },
    "status-v-dreamer": {
      en: "<strong>🏆 ICRA 2026 Workshop Best Paper Award</strong>",
      zh: "<strong>🏆 ICRA 2026 Workshop 最佳论文奖</strong>",
    },
    "status-lavira": {
      en: "ICRA · 2026",
      zh: "ICRA · 2026",
    },
    "status-mfrs": {
      en: "IEEE/CAA JAS · 2023 (CAS Zone 1, Top Journal, IF: 18.3)",
      zh: "IEEE/CAA JAS · 2023（中科院一区 TOP，影响因子：18.3）",
    },
    "summary-uni-lavira": {
      en: "A unified training-free embodied navigation framework spanning VLN-CE, ObjectNav, EQA, and Aerial-VLN across multiple robot platforms.",
      zh: "一个统一的免训练具身导航框架，覆盖多种机器人平台和多种具身导航任务，例如 VLN-CE、ObjectNav、EQA 和 Aerial-VLN。",
    },
    "summary-v-dreamer": {
      en: "A fully automated framework that turns language instructions into simulation-ready scenes and executable robot trajectories using video generation priors.",
      zh: "一个利用视频生成先验，将语言指令自动转化为可用仿真场景和可执行机器人轨迹的框架。",
    },
    "summary-lavira": {
      en: "A zero-shot VLN framework that decomposes navigation into language, vision, and robot actions for stronger generalization in continuous environments.",
      zh: "一个将导航分解为语言、视觉和机器人动作的零样本 VLN 框架，增强连续环境中的泛化能力。",
    },
    "summary-mfrs": {
      en: "A magnetic-field-based reward shaping method for efficient exploration and goal-reaching in goal-conditioned reinforcement learning.",
      zh: "一种面向目标条件强化学习的磁场奖励塑形方法，用于提升探索与目标到达效率。",
    },
    "resource-project": {
      en: "Project",
      zh: "项目",
    },
    "resource-paper": {
      en: "Paper",
      zh: "论文",
    },
    "resource-code": {
      en: "Code",
      zh: "代码",
    },
    "resource-dataset": {
      en: "Dataset",
      zh: "数据集",
    },

    "heading-education": {
      en: "Education",
      zh: "教育经历",
    },
    "date-edu-phd-start": {
      en: "Sep. 2024",
      zh: "2024年9月",
    },
    "date-edu-phd-end": {
      en: "Jun. 2028",
      zh: "2028年6月",
    },
    "date-expected": {
      en: "(expected)",
      zh: "（预计）",
    },
    "date-edu-master-start": {
      en: "Sep. 2021",
      zh: "2021年9月",
    },
    "date-edu-master-end": {
      en: "Jun. 2024",
      zh: "2024年6月",
    },
    "date-edu-bachelor-start": {
      en: "Sep. 2017",
      zh: "2017年9月",
    },
    "date-edu-bachelor-end": {
      en: "Jun. 2021",
      zh: "2021年6月",
    },
    "education-phd-institution": {
      en: `<a href="https://www.nju.edu.cn/en/">Nanjing University</a> &amp; <a href="https://english.ia.cas.cn/">Institute of Automation, Chinese Academy of Sciences</a>`,
      zh: `<a href="https://www.nju.edu.cn/en/">南京大学</a> &amp; <a href="https://english.ia.cas.cn/">中国科学院自动化研究所</a>`,
    },
    "education-phd-program": {
      en: "Ph.D. Student in Computer Science and Engineering",
      zh: "计算机科学与技术专业 · 博士研究生",
    },
    "education-phd-mentors": {
      en: `Supervised by <a href="https://cs.nju.edu.cn/huojing/">Assoc. Prof. Jing Huo</a> and <a href="https://people.ucas.ac.cn/~yifanzhang">Prof. Yifan Zhang</a>`,
      zh: `导师：<a href="https://cs.nju.edu.cn/huojing/">霍静 副教授</a>、<a href="https://people.ucas.ac.cn/~yifanzhang">张一帆 教授</a>`,
    },
    "education-master-institution": {
      en: `<a href="https://www.nju.edu.cn/en/">Nanjing University</a>`,
      zh: `<a href="https://www.nju.edu.cn/en/">南京大学</a>`,
    },
    "education-master-program": {
      en: "M.Eng. in Control Science and Engineering",
      zh: "控制科学与工程专业 · 工学硕士",
    },
    "education-master-mentors": {
      en: `Advised by <a href="https://heyuanmingong.github.io/">Assoc. Prof. Zhi Wang</a> and <a href="https://ra.nju.edu.cn/szll/zzjs/20251120/i352846.html">Prof. Chunlin Chen</a>`,
      zh: `导师：<a href="https://heyuanmingong.github.io/">王志 副教授</a>、<a href="https://ra.nju.edu.cn/szll/zzjs/20251120/i352846.html">陈春林 教授</a>`,
    },
    "education-bachelor-institution": {
      en: `<a href="https://www.ecust.edu.cn/en/">East China University of Science and Technology</a>`,
      zh: `<a href="https://www.ecust.edu.cn/en/">华东理工大学</a>`,
    },
    "education-bachelor-program": {
      en: "B.Eng. in Mechanical Design, Manufacturing and Automation",
      zh: "机械设计制造及其自动化专业 · 工学学士",
    },
    "heading-internships": {
      en: "Internships",
      zh: "实习经历",
    },
    "date-intern-start": {
      en: "Jun. 2023",
      zh: "2023年6月",
    },
    "date-intern-end": {
      en: "Mar. 2024",
      zh: "2024年3月",
    },
    "internship-institution": {
      en: `<a href="https://tairos.tencent.com/">Tencent Robotics X Lab</a>`,
      zh: `<a href="https://tairos.tencent.com/">腾讯 Robotics X 实验室</a>`,
    },
    "internship-detail": {
      en: `Intern · Mentored by <a href="https://teaganli.github.io/">Tingguang Li</a>`,
      zh: `实习生 · 导师：<a href="https://teaganli.github.io/">李珽光</a>`,
    },
    "footer-updated": {
      en: "Last updated July 2026",
      zh: "最后更新于 2026 年 7 月",
    },
  };

  const root = document.documentElement;
  const languageButton = document.querySelector("#language-toggle");
  const themeButton = document.querySelector("#theme-toggle");
  const languageLabel = languageButton.querySelector(".site-control__language");

  function readPreference(key, fallback) {
    try {
      return window.localStorage.getItem(key) || fallback;
    } catch {
      return fallback;
    }
  }

  function savePreference(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // The controls remain functional when storage is unavailable.
    }
  }

  function updateControlLabels() {
    const language = root.dataset.language;
    const theme = root.dataset.theme;
    const languageAction = language === "zh" ? "Switch to English" : "切换到中文";
    const themeAction = theme === "dark"
      ? (language === "zh" ? "切换到浅色模式" : "Switch to light mode")
      : (language === "zh" ? "切换到深色模式" : "Switch to dark mode");

    languageLabel.textContent = language === "zh" ? "EN" : "中";
    languageButton.setAttribute("aria-label", languageAction);
    languageButton.setAttribute("title", languageAction);
    languageButton.setAttribute("aria-pressed", String(language === "zh"));
    themeButton.setAttribute("aria-label", themeAction);
    themeButton.setAttribute("title", themeAction);
    themeButton.setAttribute("aria-pressed", String(theme === "dark"));
  }

  const BRAND_RE = /\b(?:Uni-|Ultra-)?LaViRA(?:\s*×\s*RSI|-M³)?(?![A-Za-z0-9_])/g;

  function skipBrand(parent) {
    return (
      !parent ||
      parent.namespaceURI === "http://www.w3.org/2000/svg" ||
      /^(SCRIPT|STYLE|NOSCRIPT|TITLE|DESC|TEXTAREA|INPUT|CODE|PRE)$/.test(parent.nodeName) ||
      (parent.closest && parent.closest(".lv-word, #lavira-title"))
    );
  }

  function wrapBrands(rootEl) {
    if (!rootEl || !document.createTreeWalker) {
      return;
    }
    const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, null);
    const todo = [];
    let node;
    while ((node = walker.nextNode())) {
      if (skipBrand(node.parentNode)) {
        continue;
      }
      BRAND_RE.lastIndex = 0;
      if (BRAND_RE.test(node.nodeValue)) {
        todo.push(node);
      }
    }
    todo.forEach((textNode) => {
      const parent = textNode.parentNode;
      if (!parent) {
        return;
      }
      const value = textNode.nodeValue;
      BRAND_RE.lastIndex = 0;
      const frag = document.createDocumentFragment();
      let last = 0;
      let match;
      while ((match = BRAND_RE.exec(value))) {
        if (match.index > last) {
          frag.appendChild(document.createTextNode(value.slice(last, match.index)));
        }
        const span = document.createElement("span");
        span.className = "lv-word";
        span.textContent = match[0];
        frag.appendChild(span);
        last = match.index + match[0].length;
      }
      if (last < value.length) {
        frag.appendChild(document.createTextNode(value.slice(last)));
      }
      parent.replaceChild(frag, textNode);
    });
  }

  function applyLanguage(language, persist = true) {
    const nextLanguage = language === "zh" ? "zh" : "en";
    root.dataset.language = nextLanguage;
    root.lang = nextLanguage === "zh" ? "zh-CN" : "en";
    document.querySelectorAll("[data-i18n]").forEach((element) => {
      const entry = TRANSLATIONS[element.dataset.i18n];
      if (entry) {
        if (element.namespaceURI === "http://www.w3.org/2000/svg") {
          element.textContent = entry[nextLanguage];
        } else {
          element.innerHTML = entry[nextLanguage];
        }
      }
    });
    wrapBrands(document.body);
    if (persist) {
      savePreference("hongyu-home:language", nextLanguage);
    }
    updateControlLabels();
  }

  function applyTheme(theme, persist = true) {
    const nextTheme = theme === "dark" ? "dark" : "light";
    root.dataset.theme = nextTheme;
    if (persist) {
      savePreference("hongyu-home:theme", nextTheme);
    }
    updateControlLabels();
  }

  languageButton.addEventListener("click", () => {
    applyLanguage(root.dataset.language === "zh" ? "en" : "zh");
  });

  themeButton.addEventListener("click", () => {
    applyTheme(root.dataset.theme === "dark" ? "light" : "dark");
  });

  applyTheme(readPreference("hongyu-home:theme", "light"), false);
  applyLanguage(readPreference("hongyu-home:language", "en"), false);

  if ("MutationObserver" in window) {
    new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        mutation.addedNodes.forEach((added) => {
          if (added.nodeType !== 1) {
            return;
          }
          added.querySelectorAll(".agent-empty, .agent-chips button").forEach(wrapBrands);
        });
      });
    }).observe(document.body, { childList: true, subtree: true });
  }

  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll(".lv-film video").forEach((video) => {
      video.removeAttribute("autoplay");
      video.pause();
    });
  }
})();
