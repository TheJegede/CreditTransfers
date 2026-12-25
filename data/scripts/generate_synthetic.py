"""Synthetic dataset generator for Transfer Credit AI demo.

Usage:
    python data/scripts/generate_synthetic.py [--seed N] [--output-dir PATH]

Outputs (to data/generated/ by default):
    catalog.json          130 receiving-institution catalog courses
    transcripts.json      1,000 sending course rows (200 per institution)
    articulation.csv      175 known sending→receiving equivalencies
    ground_truth.csv      the right answer for every transcript row, by row_id

Never give ground_truth.csv to the matcher: it is for scoring it. seed.py uses row_id as the
id of the course in the database, so results can be joined to it.

Limits: 130 courses are handwritten, the others are catalog courses reworded by the rules below.
A score on this data shows that the matcher works, not how well it does on real transcripts.
Like a real transcript, most rows have no description.
"""

import argparse
import csv
import json
import random
import re
import uuid
from pathlib import Path

_ROW_NAMESPACE = uuid.UUID("6f1b2a54-8c1e-4e0b-9a59-0d7f3c1a2b10")

# ---------------------------------------------------------------------------
# Receiving catalog course definitions
# ---------------------------------------------------------------------------

CATALOG: list[dict] = []

_DEPT_COURSES: dict[str, list[dict]] = {
    "MATH": [
        ("110", "College Algebra", "100", 3.0, "Algebraic expressions, equations, and inequalities. Functions including linear, quadratic, polynomial, rational, exponential, and logarithmic. Systems of equations, matrices, and determinants. Emphasis on modeling and applications."),
        ("115", "Pre-Calculus", "100", 4.0, "Preparation for calculus. Topics include polynomial, rational, exponential, logarithmic, and trigonometric functions; analytic geometry; sequences and series. Problem-solving emphasis throughout."),
        ("120", "Trigonometry", "100", 3.0, "Circular functions, trigonometric equations and identities, inverse trigonometric functions, complex numbers, polar coordinates, and vectors. Applications to physics and engineering."),
        ("130", "Introduction to Statistics", "100", 3.0, "Descriptive statistics, probability theory, random variables, sampling distributions, estimation, hypothesis testing, correlation, and regression. Statistical software used throughout."),
        ("140", "Finite Mathematics", "100", 3.0, "Topics include linear equations, matrices, linear programming, combinatorics, probability, and Markov chains. Applications to business, economics, and the social sciences."),
        ("150", "Calculus I", "200", 4.0, "Limits, continuity, differentiation of algebraic and transcendental functions, applications of derivatives including optimization and related rates, and an introduction to integration via the Fundamental Theorem of Calculus."),
        ("151", "Calculus II", "200", 4.0, "Techniques of integration, improper integrals, applications of the integral, sequences and series including power series and Taylor series, parametric equations, and polar coordinates."),
        ("152", "Calculus III", "200", 4.0, "Multivariable calculus: vectors, vector-valued functions, partial derivatives, multiple integrals, vector calculus including Green's Theorem, Stokes' Theorem, and the Divergence Theorem."),
        ("200", "Introduction to Mathematical Proof", "200", 3.0, "Logic, sets, functions, relations, induction, and proof techniques including direct proof, proof by contradiction, and proof by contrapositive. Preparation for upper-division mathematics."),
        ("210", "Discrete Mathematics", "200", 3.0, "Logic, sets, functions, combinatorics, graph theory, trees, algorithm analysis, and discrete probability. Applications to computer science and digital systems."),
        ("220", "Linear Algebra", "200", 3.0, "Systems of linear equations, matrices, determinants, vector spaces, linear transformations, eigenvalues and eigenvectors, inner product spaces, and applications to differential equations and data science."),
        ("230", "Ordinary Differential Equations", "200", 3.0, "First-order ODEs, linear higher-order ODEs with constant coefficients, systems of differential equations, Laplace transforms, series solutions, and numerical methods. Applications to physics and engineering."),
        ("240", "Probability and Statistics for Engineers", "200", 3.0, "Probability, random variables, discrete and continuous distributions, joint distributions, expectation, central limit theorem, parameter estimation, hypothesis testing, regression, and quality control."),
        ("310", "Abstract Algebra", "300", 3.0, "Groups, subgroups, quotient groups, homomorphisms, rings, ideals, fields, polynomial rings, and Galois theory. Emphasis on rigorous proof and algebraic structure."),
        ("320", "Real Analysis", "300", 3.0, "Rigorous development of the real number system, sequences, series, limits, continuity, differentiation, integration, and uniform convergence. Proof-intensive course."),
        ("330", "Complex Analysis", "300", 3.0, "Complex numbers, analytic functions, Cauchy–Riemann equations, contour integration, Cauchy's theorem, Taylor and Laurent series, residues, and conformal mappings."),
        ("340", "Numerical Analysis", "300", 3.0, "Numerical solutions of equations, interpolation, numerical differentiation and integration, numerical linear algebra, initial-value problems. Implementation in Python or MATLAB."),
        ("350", "Partial Differential Equations", "300", 3.0, "Fourier series, boundary value problems, heat equation, wave equation, Laplace's equation, separation of variables, and Sturm–Liouville theory."),
        ("360", "Mathematical Modeling", "300", 3.0, "Formulation and analysis of mathematical models in the natural and social sciences. Deterministic and stochastic models, dimensional analysis, simulation, and communication of results."),
        ("420", "Advanced Linear Algebra", "400", 3.0, "Jordan canonical form, bilinear forms, tensor products, modules over rings, spectral theory, and applications to quantum mechanics and optimization."),
        ("490", "Senior Seminar in Mathematics", "400", 3.0, "Capstone reading and writing course. Students present and critique mathematical literature; complete an independent project; and develop communication skills for academic and professional contexts."),
    ],
    "CS": [
        ("101", "Introduction to Computer Science", "100", 3.0, "Computational thinking, problem decomposition, algorithm design, and programming in Python. Topics include variables, control flow, functions, lists, dictionaries, and basic object-oriented programming. No prior experience required."),
        ("110", "Introduction to Programming", "100", 4.0, "Programming fundamentals in Python. Variables, types, expressions, control structures, functions, recursion, file I/O, exceptions, and modules. Lab exercises reinforce lecture concepts."),
        ("115", "Introduction to Web Development", "100", 3.0, "HTML5, CSS3, and JavaScript fundamentals. Responsive design, DOM manipulation, event handling, fetch API, and an introduction to front-end frameworks. Accessible design principles throughout."),
        ("120", "Discrete Structures for CS", "100", 3.0, "Logic, sets, functions, relations, induction, combinatorics, graph theory, and algorithm analysis as applied to computer science. Co-requisite: CS 110 or equivalent programming experience."),
        ("200", "Object-Oriented Programming", "200", 3.0, "Object-oriented design in Java or Python: classes, inheritance, polymorphism, interfaces, generics, exception handling, unit testing, and design patterns. Emphasis on software engineering practice."),
        ("210", "Data Structures", "200", 4.0, "Lists, stacks, queues, trees, heaps, hash tables, and graphs. Implementation, complexity analysis, and trade-offs. Prerequisite: CS 200 or equivalent."),
        ("215", "Computer Organization and Architecture", "200", 3.0, "Digital logic, Boolean algebra, combinational and sequential circuits, instruction set architecture, assembly language, memory hierarchy, and I/O systems."),
        ("220", "Algorithms and Complexity", "200", 3.0, "Algorithm design paradigms: divide-and-conquer, dynamic programming, greedy algorithms, backtracking. Graph algorithms, computational complexity, NP-completeness, and approximation algorithms."),
        ("230", "Database Systems", "200", 3.0, "Relational model, SQL, query optimization, normalization, transactions, concurrency control, NoSQL databases, and introductory data modeling. Hands-on project with PostgreSQL."),
        ("240", "Operating Systems", "300", 3.0, "Processes and threads, scheduling, memory management, virtual memory, file systems, I/O, deadlock, synchronization, and security. C programming for systems contexts."),
        ("250", "Computer Networks", "300", 3.0, "OSI and TCP/IP models, physical and data-link layers, IP addressing, routing, transport layer protocols, DNS, HTTP, network security, and socket programming."),
        ("260", "Software Engineering", "300", 3.0, "Software development lifecycle, requirements engineering, design patterns, version control, testing strategies, CI/CD, agile methodologies, and team-based project development."),
        ("310", "Artificial Intelligence", "300", 3.0, "Search algorithms, constraint satisfaction, knowledge representation, planning, machine learning fundamentals, natural language processing basics, and ethical considerations in AI."),
        ("315", "Machine Learning", "300", 3.0, "Supervised and unsupervised learning, neural networks, deep learning, SVMs, decision trees, ensemble methods, model evaluation, and bias/fairness considerations. Python and scikit-learn."),
        ("320", "Programming Languages", "300", 3.0, "Syntax and semantics, parsing, type systems, functional programming, logic programming, lambda calculus, and implementation of programming language features."),
        ("330", "Theory of Computation", "300", 3.0, "Automata theory, regular languages, context-free grammars, Turing machines, decidability, reducibility, and computational complexity including P vs. NP."),
        ("340", "Computer Security", "300", 3.0, "Cryptography, network security, authentication, access control, buffer overflows, web vulnerabilities, malware, reverse engineering, and ethical hacking principles."),
        ("350", "Compilers", "400", 3.0, "Lexical analysis, parsing, semantic analysis, intermediate code generation, optimization, and code generation. Students build a compiler for a small language."),
        ("360", "Distributed Systems", "400", 3.0, "Distributed computing models, consensus protocols, distributed transactions, fault tolerance, CAP theorem, replication, and case studies of real-world distributed systems."),
        ("410", "Senior Capstone in Computer Science", "400", 3.0, "Year-long team project applying software engineering skills to a substantial real-world problem. Deliverables include requirements, design, implementation, testing, and demonstration."),
    ],
    "ENG": [
        ("101", "English Composition I", "100", 3.0, "Fundamentals of academic writing: thesis development, argument construction, evidence integration, paragraph organization, and revision. Students write multiple drafts of analytical essays."),
        ("102", "English Composition II", "100", 3.0, "Argumentative and research writing. Students design a research question, conduct library research, evaluate sources, and produce a substantial research paper. Prerequisite: ENG 101."),
        ("110", "Introduction to Literature", "100", 3.0, "Close reading of poetry, fiction, and drama from multiple traditions. Emphasis on literary analysis, terminology, and written response. Introduction to diverse voices in world literature."),
        ("115", "Technical Writing", "100", 3.0, "Writing for professional and technical contexts: reports, instructions, proposals, email, and documentation. Audience analysis, visual design, and plain language principles."),
        ("120", "Creative Writing", "100", 3.0, "Craft of fiction and poetry. Workshops, craft readings, and revision. Students write and revise short stories, flash fiction, and poems; discuss published work in workshop format."),
        ("200", "American Literature I", "200", 3.0, "Colonial to Civil War period. Puritanism, the Enlightenment, Romanticism, and the antebellum novel. Works by Edwards, Franklin, Emerson, Thoreau, Hawthorne, Melville, Poe, and Whitman."),
        ("201", "American Literature II", "200", 3.0, "Civil War to present. Realism, Naturalism, Modernism, and postmodernism. Works by Twain, James, Crane, Hemingway, Faulkner, Morrison, and O'Brien."),
        ("210", "British Literature I", "200", 3.0, "Old English through the eighteenth century. Beowulf, Chaucer, Shakespeare, Milton, and Dryden. Historical and cultural contexts of each period."),
        ("211", "British Literature II", "200", 3.0, "Romanticism through the twentieth century. Blake, Wordsworth, Keats, Brontë, Dickens, Hardy, Woolf, and Beckett."),
        ("220", "World Literature", "200", 3.0, "Global literary traditions in translation. Works from Asia, Africa, Latin America, the Middle East, and Europe. Themes of migration, colonialism, resistance, and identity."),
        ("230", "Introduction to Linguistics", "200", 3.0, "Language structure, phonology, morphology, syntax, semantics, pragmatics, language acquisition, and sociolinguistics. Survey of linguistic diversity and change."),
        ("310", "Advanced Composition", "300", 3.0, "Advanced academic writing for upper-division students. Scholarly argument, disciplinary conventions, synthesis of sources, and extended research projects."),
        ("320", "Shakespeare", "300", 3.0, "Major plays and poems: comedies, histories, tragedies, and romances. Historical contexts, performance history, and contemporary criticism. Close reading and essay writing."),
        ("330", "Literature and Environment", "300", 3.0, "Ecocriticism and representations of nature in literature. Pastoral, wilderness, climate fiction, and indigenous ecological knowledge. From Thoreau to contemporary cli-fi."),
        ("340", "Rhetoric and Persuasion", "300", 3.0, "Classical and contemporary rhetoric. Analysis of argumentative texts, logical and ethical appeals, visual rhetoric, and digital persuasion. Students produce a multimodal persuasive project."),
        ("410", "Senior Seminar in English", "400", 3.0, "Capstone seminar in literary studies. Intensive reading in a focused topic; independent research paper of 20-25 pages; workshop and peer review. Prerequisites: ENG 310 and one 300-level literature course."),
    ],
    "BIO": [
        ("101", "General Biology I", "100", 4.0, "Introduction to cell biology, genetics, and molecular biology. Cell structure and function, DNA replication and gene expression, mitosis and meiosis, Mendelian and molecular genetics. Lab included."),
        ("102", "General Biology II", "100", 4.0, "Evolution, ecology, and organismal diversity. Natural selection, population genetics, phylogenetics, ecosystems, and survey of major kingdoms. Lab included. Prerequisite: BIO 101."),
        ("110", "Environmental Science", "100", 3.0, "Ecological principles, biodiversity, climate change, resource management, pollution, and conservation biology. Interdisciplinary approach integrating biology, chemistry, and policy."),
        ("200", "Genetics", "200", 3.0, "Mendelian genetics, linkage and recombination, chromosome structure, molecular genetics, gene regulation, genomics, and population genetics. Problem sets emphasizing quantitative reasoning."),
        ("210", "Cell Biology", "200", 3.0, "Cell structure, organelles, membrane dynamics, signal transduction, cytoskeleton, cell cycle, apoptosis, and cancer. Integration of biochemistry and microscopy."),
        ("220", "Microbiology", "200", 4.0, "Prokaryotic diversity, bacterial physiology and genetics, viral replication, host-pathogen interactions, immune responses, antimicrobial agents, and public health applications. Lab included."),
        ("230", "Ecology", "200", 3.0, "Ecological principles at the individual, population, community, and ecosystem levels. Population dynamics, species interactions, nutrient cycling, energy flow, and conservation."),
        ("240", "Anatomy and Physiology I", "200", 4.0, "Integumentary, skeletal, muscular, and nervous systems. Histology, organ structure, physiological mechanisms, and homeostasis. Lab includes dissection and physiological measurements."),
        ("241", "Anatomy and Physiology II", "200", 4.0, "Endocrine, cardiovascular, lymphatic, respiratory, digestive, urinary, and reproductive systems. Continuation of BIO 240. Lab included."),
        ("300", "Biochemistry", "300", 3.0, "Structure and function of proteins, carbohydrates, lipids, and nucleic acids; enzyme kinetics; metabolic pathways including glycolysis, TCA cycle, and oxidative phosphorylation."),
        ("310", "Evolutionary Biology", "300", 3.0, "Mechanisms of evolution, natural selection, sexual selection, genetic drift, speciation, phylogenetics, macroevolution, and the history of life. Contemporary evidence and applications."),
        ("320", "Developmental Biology", "300", 3.0, "Fertilization, cleavage, gastrulation, organogenesis, and stem cell biology. Molecular signals controlling development and their implications for regenerative medicine and cancer."),
        ("330", "Immunology", "300", 3.0, "Innate and adaptive immunity, antigen recognition, lymphocyte development, antibodies, MHC, cytokines, vaccines, autoimmunity, and immunodeficiency disorders."),
        ("410", "Bioinformatics", "400", 3.0, "Sequence alignment, database searching, phylogenetic analysis, genome assembly, RNA-seq analysis, and structural bioinformatics. Python and R programming for biological data."),
        ("490", "Senior Thesis Research", "400", 3.0, "Independent laboratory or computational research project under faculty supervision. Students design experiments, collect and analyze data, and present findings in a written thesis and public presentation."),
    ],
    "CHEM": [
        ("101", "General Chemistry I", "100", 4.0, "Atomic theory, chemical bonding, stoichiometry, gases, thermochemistry, liquids, solids, and solutions. Lab emphasizes quantitative techniques and safety. Prerequisite: high school chemistry or placement test."),
        ("102", "General Chemistry II", "100", 4.0, "Chemical kinetics, chemical equilibrium, acids and bases, electrochemistry, thermodynamics, and nuclear chemistry. Lab included. Prerequisite: CHEM 101."),
        ("200", "Organic Chemistry I", "200", 4.0, "Structure, bonding, and reactivity of organic molecules. Stereochemistry, nomenclature, nucleophilic substitution, elimination reactions, and IR/NMR spectroscopy. Lab included."),
        ("201", "Organic Chemistry II", "200", 4.0, "Carbonyl chemistry, aromatic substitution, amines, carbohydrates, amino acids, and polymers. Multi-step synthesis and spectroscopic analysis. Lab included. Prerequisite: CHEM 200."),
        ("210", "Analytical Chemistry", "300", 3.0, "Classical and instrumental methods of chemical analysis: gravimetry, titrimetry, spectrophotometry, chromatography, and electrochemistry. Statistical data analysis and uncertainty."),
        ("220", "Physical Chemistry I", "300", 3.0, "Thermodynamics of gases, liquids, solutions, and chemical equilibria. Laws of thermodynamics, entropy, Gibbs free energy, and phase equilibria."),
        ("221", "Physical Chemistry II", "300", 3.0, "Quantum mechanics, atomic and molecular structure, spectroscopy, statistical mechanics, and chemical kinetics. Prerequisite: CHEM 220 and MATH 230."),
        ("310", "Biochemistry for Chemistry Majors", "300", 3.0, "Thermodynamics of biological systems, enzyme kinetics, metabolic pathways, bioenergetics, and molecular biology. Quantitative emphasis. Lab included."),
        ("400", "Advanced Inorganic Chemistry", "400", 3.0, "Symmetry and group theory, coordination chemistry, organometallic chemistry, bioinorganic chemistry, and solid-state materials."),
    ],
    "HIST": [
        ("101", "United States History I", "100", 3.0, "Colonial foundations through Reconstruction. Native American contact, colonial society, Revolution, Constitution, early republic, Jacksonian democracy, antebellum reform, Civil War, and Reconstruction."),
        ("102", "United States History II", "100", 3.0, "Gilded Age through the present. Industrialization, Progressivism, World Wars, Great Depression, Cold War, civil rights movement, and contemporary America."),
        ("110", "World History I", "100", 3.0, "Prehistory through 1500 CE. River valley civilizations, classical empires, world religions, medieval societies, and cross-cultural exchange. Thematic and comparative approach."),
        ("111", "World History II", "100", 3.0, "1500 CE to present. European expansion, Atlantic slave trade, Scientific Revolution, Enlightenment, industrialization, imperialism, World Wars, decolonization, and globalization."),
        ("200", "American Government", "200", 3.0, "Constitutional foundations, federalism, separation of powers, Congress, the presidency, the judiciary, civil liberties, civil rights, political parties, elections, and public policy."),
        ("210", "Western Civilization I", "200", 3.0, "Ancient Near East through the Renaissance. Mesopotamia, ancient Greece, Rome, early Christianity, medieval Europe, and the Renaissance. Intellectual and cultural history."),
        ("211", "Western Civilization II", "200", 3.0, "Reformation through twentieth century. Scientific Revolution, Enlightenment, French Revolution, industrialization, nationalism, World Wars, the Holocaust, and Cold War."),
        ("220", "African American History", "200", 3.0, "African origins, slavery, resistance, Civil War and Reconstruction, Jim Crow, Great Migration, Harlem Renaissance, civil rights movement, Black Power, and contemporary struggles."),
        ("300", "Historical Methods", "300", 3.0, "Reading primary sources, archival research, oral history, quantitative methods, historiography, and historical writing. Students complete an original research project."),
        ("310", "Modern Latin America", "300", 3.0, "Independence movements, liberalism and conservatism, export economies, revolution (Mexico, Cuba, Nicaragua), populism, military rule, liberation theology, and neoliberalism."),
        ("400", "Senior Seminar in History", "400", 3.0, "Capstone research seminar. Students develop a substantial original research paper (25-30 pages) using primary sources. Historiographical analysis, draft workshops, and oral presentation."),
    ],
    "PSYC": [
        ("101", "Introduction to Psychology", "100", 3.0, "Survey of psychology: biological bases of behavior, sensation and perception, consciousness, learning, memory, cognition, language, development, motivation, emotion, personality, social psychology, and mental disorders."),
        ("200", "Research Methods in Psychology", "200", 3.0, "Scientific method, research design, measurement, sampling, descriptive and inferential statistics, APA format, and ethical principles in psychological research. Students design and analyze a research study."),
        ("210", "Developmental Psychology", "200", 3.0, "Human development across the lifespan: prenatal, infancy, childhood, adolescence, adulthood, and old age. Biological, cognitive, and social-emotional development."),
        ("220", "Abnormal Psychology", "200", 3.0, "Classification, etiology, and treatment of psychological disorders including anxiety, mood, psychotic, personality, and neurodevelopmental disorders. DSM-5 framework and critical perspectives."),
        ("230", "Social Psychology", "200", 3.0, "Social influence, conformity, obedience, attitude formation and change, stereotyping and prejudice, group dynamics, aggression, altruism, and interpersonal attraction."),
        ("240", "Cognitive Psychology", "200", 3.0, "Attention, perception, memory, representation, problem solving, reasoning, decision making, and language. Cognitive neuroscience approaches and real-world applications."),
        ("300", "Biopsychology", "300", 3.0, "Neural bases of behavior: neuroanatomy, neural communication, hormones, sensory and motor systems, sleep, learning and memory, language, psychological disorders, and psychopharmacology."),
        ("310", "Personality Psychology", "300", 3.0, "Major theories of personality: psychodynamic, humanistic, trait, cognitive-social, and biological. Assessment methods and applications to clinical, health, and organizational contexts."),
        ("320", "Health Psychology", "300", 3.0, "Psychological, behavioral, and social factors in health and illness. Stress and coping, health behavior change, chronic illness, pain, and the patient-provider relationship."),
        ("400", "Psychological Testing and Assessment", "400", 3.0, "Theory and practice of psychological assessment: reliability, validity, test construction, intelligence testing, personality assessment, and neuropsychological screening. Ethical and cultural considerations."),
    ],
    "ECON": [
        ("101", "Principles of Microeconomics", "100", 3.0, "Supply and demand, elasticity, consumer choice, production and costs, market structures (perfect competition, monopoly, oligopoly), externalities, and public goods."),
        ("102", "Principles of Macroeconomics", "100", 3.0, "National income accounting, GDP measurement, unemployment, inflation, aggregate demand and supply, fiscal and monetary policy, economic growth, and international trade."),
        ("200", "Intermediate Microeconomics", "200", 3.0, "Consumer and producer theory, general equilibrium, welfare economics, game theory, information economics, and market failure. Calculus-based analysis. Prerequisite: ECON 101 and MATH 115."),
        ("210", "Intermediate Macroeconomics", "200", 3.0, "Consumption, investment, IS-LM model, aggregate demand and supply, monetary policy, fiscal policy, open economy macroeconomics, and economic growth models."),
        ("220", "Statistics for Economics", "200", 3.0, "Probability, estimation, hypothesis testing, regression analysis, and time series. Applications to economic data analysis using statistical software."),
        ("300", "Econometrics", "300", 3.0, "Multiple regression, inference, heteroskedasticity, serial correlation, instrumental variables, panel data, and limited dependent variable models. Stata or R. Prerequisite: ECON 220."),
        ("310", "Labor Economics", "300", 3.0, "Labor supply and demand, human capital, wage determination, discrimination, unions, unemployment, and immigration. Empirical evidence and policy applications."),
        ("320", "Public Finance", "300", 3.0, "Government expenditure, taxation, fiscal federalism, social insurance, cost-benefit analysis, and externalities. U.S. budget policy and international comparisons."),
        ("400", "Senior Seminar in Economics", "400", 3.0, "Research seminar. Students complete an original empirical research paper: identify a question, review literature, assemble data, apply econometric methods, and present findings."),
    ],
    "PHYS": [
        ("101", "Physics I: Mechanics", "100", 4.0, "Kinematics, Newton's laws, work and energy, momentum, rotational motion, oscillations, and gravitation. Calculus-based. Lab included. Co-requisite: MATH 150."),
        ("102", "Physics II: Electricity, Magnetism, and Optics", "100", 4.0, "Electrostatics, circuits, magnetic fields, electromagnetic induction, electromagnetic waves, and geometric and wave optics. Calculus-based. Lab included. Prerequisite: PHYS 101."),
        ("111", "Conceptual Physics", "100", 3.0, "Qualitative survey of mechanics, thermodynamics, electricity, magnetism, waves, and modern physics. For non-science majors. Lab included. No calculus prerequisite."),
        ("115", "Physics for Life Sciences I", "100", 4.0, "Mechanics, fluids, thermodynamics, and wave motion. Algebra-based. Applications to biological systems. Lab included. For pre-health students."),
        ("116", "Physics for Life Sciences II", "100", 4.0, "Electricity, magnetism, optics, and modern physics. Algebra-based. Applications to biological and medical topics. Lab included. Prerequisite: PHYS 115."),
        ("200", "Modern Physics", "200", 3.0, "Special relativity, quantum mechanics, atomic structure, nuclear physics, and elementary particles. Bridge from classical to modern physics."),
        ("210", "Thermodynamics and Statistical Mechanics", "300", 3.0, "Laws of thermodynamics, kinetic theory, entropy, phase transitions, and statistical mechanics. Applications to heat engines, refrigerators, and phase equilibria."),
        ("220", "Electrodynamics", "300", 3.0, "Maxwell's equations in integral and differential form, electromagnetic waves, radiation, and an introduction to special relativity."),
        ("300", "Quantum Mechanics", "300", 3.0, "Schrödinger equation, wave functions, operators, angular momentum, spin, perturbation theory, and hydrogen atom. Mathematical formalism of quantum theory."),
        ("400", "Advanced Physics Laboratory", "400", 2.0, "Experiments in optics, nuclear physics, solid-state physics, and atomic spectroscopy. Data analysis, uncertainty estimation, and scientific writing."),
    ],
    "COMM": [
        ("101", "Public Speaking", "100", 3.0, "Planning, preparing, and delivering informative and persuasive speeches. Audience analysis, organization, delivery, visual aids, and managing communication anxiety. Speeches recorded and evaluated."),
        ("110", "Introduction to Communication Studies", "100", 3.0, "Overview of the communication discipline: interpersonal, group, organizational, mass, and intercultural communication. Communication models, theory, and research."),
        ("120", "Interpersonal Communication", "100", 3.0, "Communication in personal relationships: self-disclosure, perception, listening, verbal and nonverbal messages, conflict management, and relational maintenance."),
        ("200", "Mass Communication and Society", "200", 3.0, "History, structure, and effects of mass media. Print, broadcast, digital media, media effects research, media literacy, and contemporary issues including misinformation and media economics."),
        ("210", "Intercultural Communication", "200", 3.0, "Cultural values, worldviews, verbal and nonverbal communication differences, intercultural competence, and navigating cultural conflict. Emphasis on self-reflection and skill development."),
        ("220", "Small Group Communication", "200", 3.0, "Group dynamics, roles, leadership, decision making, conflict, and collaboration. Theory and practice in task-oriented groups. Team-based projects."),
        ("300", "Organizational Communication", "300", 3.0, "Communication in organizations: formal and informal networks, superior-subordinate relationships, organizational culture, change communication, and crisis communication."),
        ("310", "Communication Research Methods", "300", 3.0, "Quantitative, qualitative, and rhetorical methods in communication research. Survey design, content analysis, ethnography, and critical analysis. IRB and research ethics."),
        ("400", "Advanced Persuasion", "400", 3.0, "Theories of attitude change, persuasive message design, narrative persuasion, resistance processes, and ethical dimensions of influence. Campaign design and evaluation."),
    ],
}

# Build flat catalog list
_CATALOG_YEAR = 2025
for dept, courses in _DEPT_COURSES.items():
    for (num, title, level, credits, desc) in courses:
        CATALOG.append({
            "course_code": f"{dept} {num}",
            "department": dept,
            "title": title,
            "level": level,
            "credits": credits,
            "description": desc,
            "catalog_year": _CATALOG_YEAR,
        })

# ---------------------------------------------------------------------------
# Sending course templates per institution
# ---------------------------------------------------------------------------

_SENDING_TEMPLATES: dict[str, list[dict]] = {
    "riverside_cc": [
        # MATH equivalents
        {"code": "MATH 50", "title": "Elementary Algebra", "desc": "Fundamentals of algebra including real numbers, linear equations, inequalities, polynomials, and introductory graphing.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "MATH 55", "title": "Intermediate Algebra", "desc": "Continuation of elementary algebra: quadratic equations, rational expressions, radical expressions, and an introduction to functions.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "MATH 60", "title": "Pre-Calculus Mathematics", "desc": "Functions, transformations, polynomial and rational functions, exponential and logarithmic functions, trigonometry, and analytic geometry.", "credits": 4.0, "target": "MATH 115", "level": "100"},
        {"code": "MATH 65", "title": "Trigonometry and Analytic Geometry", "desc": "Trigonometric functions, identities, equations, inverse functions, polar coordinates, vectors, complex numbers, and conics.", "credits": 3.0, "target": "MATH 120", "level": "100"},
        {"code": "MATH 8", "title": "Elementary Statistics", "desc": "Descriptive statistics, probability, sampling distributions, confidence intervals, hypothesis testing, chi-square, and regression. Statistical software used.", "credits": 3.0, "target": "MATH 130", "level": "100"},
        {"code": "MATH 1A", "title": "Calculus I", "desc": "Limits, continuity, differentiation, and an introduction to integration. Applications include optimization, related rates, and area.", "credits": 4.0, "target": "MATH 150", "level": "200"},
        {"code": "MATH 1B", "title": "Calculus II", "desc": "Techniques of integration, applications of integration, sequences and infinite series, and an introduction to differential equations.", "credits": 4.0, "target": "MATH 151", "level": "200"},
        {"code": "MATH 1C", "title": "Calculus III", "desc": "Vectors, vector-valued functions, partial derivatives, multiple integrals, and vector analysis. Green's, Stokes', and Divergence Theorems.", "credits": 4.0, "target": "MATH 152", "level": "200"},
        {"code": "MATH 10", "title": "Finite Math", "desc": "Systems of linear equations, matrices, linear programming, sets and counting, probability, and Markov chains.", "credits": 3.0, "target": "MATH 140", "level": "100"},
        {"code": "MATH 15", "title": "Introduction to Proofs", "desc": "Logic, sets, functions, mathematical induction, and proof writing techniques for mathematics majors.", "credits": 3.0, "target": "MATH 200", "level": "200"},
        {"code": "MATH 20", "title": "Discrete Mathematics", "desc": "Logic, combinatorics, graph theory, recursion, and algorithm analysis for computer science students.", "credits": 3.0, "target": "MATH 210", "level": "200"},
        {"code": "MATH 2A", "title": "Linear Algebra", "desc": "Vectors, matrices, linear transformations, eigenvalues, and vector spaces.", "credits": 3.0, "target": "MATH 220", "level": "200"},
        {"code": "MATH 2D", "title": "Differential Equations", "desc": "First-order ODEs, second-order linear equations, series solutions, Laplace transforms, and systems of equations.", "credits": 3.0, "target": "MATH 230", "level": "200"},
        # CS equivalents
        {"code": "CS 10", "title": "Introduction to Programming", "desc": "Programming fundamentals in Python: variables, control flow, functions, lists, and dictionaries.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "CS 20", "title": "Object-Oriented Programming with Java", "desc": "Classes, objects, inheritance, polymorphism, interfaces, exceptions, and basic data structures in Java.", "credits": 3.0, "target": "CS 200", "level": "200"},
        {"code": "CS 25", "title": "Data Structures", "desc": "Arrays, linked lists, stacks, queues, trees, hash tables, and graphs. Algorithm analysis and implementation in Java.", "credits": 4.0, "target": "CS 210", "level": "200"},
        {"code": "CS 28", "title": "Discrete Structures", "desc": "Sets, relations, functions, logic, counting, and graph theory for computing students.", "credits": 3.0, "target": "CS 120", "level": "100"},
        {"code": "CS 30", "title": "Database Management Systems", "desc": "Relational databases, SQL, normalization, transactions, and NoSQL overview.", "credits": 3.0, "target": "CS 230", "level": "200"},
        # English equivalents
        {"code": "ENGL 1A", "title": "Reading and Composition", "desc": "Academic writing, critical reading, and analytical essay composition. Students write a minimum of 6,000 words.", "credits": 3.0, "target": "ENG 101", "level": "100"},
        {"code": "ENGL 1B", "title": "Critical Thinking and Writing", "desc": "Argumentative writing with sources. Evaluating evidence, constructing academic arguments, and formal research paper.", "credits": 3.0, "target": "ENG 102", "level": "100"},
        {"code": "ENGL 15", "title": "Technical Communication", "desc": "Professional and technical writing: instructions, reports, email, and proposals. Audience analysis and plain English.", "credits": 3.0, "target": "ENG 115", "level": "100"},
        {"code": "ENGL 20", "title": "Introduction to Literature", "desc": "Survey of poetry, fiction, and drama. Literary terminology and analytical writing.", "credits": 3.0, "target": "ENG 110", "level": "100"},
        # BIO equivalents
        {"code": "BIOL 1", "title": "Introduction to Biology", "desc": "Cell biology, genetics, evolution, and ecology for science majors. Lab included.", "credits": 4.0, "target": "BIO 101", "level": "100"},
        {"code": "BIOL 2", "title": "Introduction to Biology II", "desc": "Plant and animal diversity, physiology, and ecology. Continuation of BIOL 1. Lab included.", "credits": 4.0, "target": "BIO 102", "level": "100"},
        {"code": "BIOL 25", "title": "Microbiology", "desc": "Prokaryotic and eukaryotic microbiology, bacterial genetics, and pathogen-host interactions. Lab included.", "credits": 4.0, "target": "BIO 220", "level": "200"},
        {"code": "BIOL 40A", "title": "Human Anatomy and Physiology I", "desc": "Histology, integumentary, skeletal, muscular, and nervous system anatomy and physiology. Lab dissection included.", "credits": 4.0, "target": "BIO 240", "level": "200"},
        {"code": "BIOL 40B", "title": "Human Anatomy and Physiology II", "desc": "Endocrine, cardiovascular, respiratory, digestive, urinary, and reproductive systems. Lab included.", "credits": 4.0, "target": "BIO 241", "level": "200"},
        # CHEM equivalents
        {"code": "CHEM 1A", "title": "General Chemistry I", "desc": "Atomic structure, periodic trends, bonding, stoichiometry, gases, and thermochemistry. Lab included.", "credits": 4.0, "target": "CHEM 101", "level": "100"},
        {"code": "CHEM 1B", "title": "General Chemistry II", "desc": "Equilibrium, acids and bases, kinetics, thermodynamics, electrochemistry, and nuclear chemistry. Lab included.", "credits": 4.0, "target": "CHEM 102", "level": "100"},
        {"code": "CHEM 12A", "title": "Organic Chemistry I", "desc": "Structure and reactivity of organic molecules, stereochemistry, SN1, SN2, E1, E2 reactions, and spectroscopy.", "credits": 4.0, "target": "CHEM 200", "level": "200"},
        # HIST equivalents
        {"code": "HIST 17A", "title": "United States History I", "desc": "Colonial America through Reconstruction. Political, social, and economic development.", "credits": 3.0, "target": "HIST 101", "level": "100"},
        {"code": "HIST 17B", "title": "United States History II", "desc": "Post-Civil War to present. Industrialization, reform movements, world wars, and contemporary issues.", "credits": 3.0, "target": "HIST 102", "level": "100"},
        # PSYC equivalents
        {"code": "PSYC 1", "title": "Introduction to Psychology", "desc": "Survey course covering biological, developmental, cognitive, social, and clinical perspectives in psychology.", "credits": 3.0, "target": "PSYC 101", "level": "100"},
        {"code": "PSYC 5", "title": "Social Psychology", "desc": "Social influence, attitudes, group behavior, prejudice, and interpersonal relationships.", "credits": 3.0, "target": "PSYC 230", "level": "200"},
        # COMM equivalents
        {"code": "SPCH 1", "title": "Public Speaking", "desc": "Preparation and delivery of speeches. Organization, delivery, and managing communication anxiety.", "credits": 3.0, "target": "COMM 101", "level": "100"},
    ],
    "green_valley_state": [
        {"code": "MTH 1150", "title": "College Algebra", "desc": "Algebraic functions, equations, and graphing. Preparation for calculus.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "MTH 1200", "title": "Pre-Calculus", "desc": "Functions, trigonometry, and analytic geometry. Preparation for Calculus I.", "credits": 4.0, "target": "MATH 115", "level": "100"},
        {"code": "MTH 1300", "title": "Introduction to Statistics", "desc": "Descriptive statistics, probability, inference, and regression.", "credits": 3.0, "target": "MATH 130", "level": "100"},
        {"code": "MTH 2210", "title": "Calculus I", "desc": "Limits, derivatives, and introduction to integration. Applications to science and engineering.", "credits": 4.0, "target": "MATH 150", "level": "200"},
        {"code": "MTH 2220", "title": "Calculus II", "desc": "Integration techniques, series, and differential equations introduction.", "credits": 4.0, "target": "MATH 151", "level": "200"},
        {"code": "MTH 2230", "title": "Multivariable Calculus", "desc": "Vectors, partial derivatives, multiple integrals, and vector fields.", "credits": 4.0, "target": "MATH 152", "level": "200"},
        {"code": "MTH 2250", "title": "Linear Algebra", "desc": "Matrices, linear systems, vector spaces, and eigenvalues.", "credits": 3.0, "target": "MATH 220", "level": "200"},
        {"code": "MTH 2260", "title": "Differential Equations", "desc": "First and higher-order ODEs with applications. Laplace transforms and systems.", "credits": 3.0, "target": "MATH 230", "level": "200"},
        {"code": "CIS 1100", "title": "Intro to Computer Science", "desc": "Algorithmic thinking and Python programming. Problem-solving, data types, control flow.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "CIS 2200", "title": "Data Structures and Algorithms", "desc": "Linear and non-linear data structures, algorithm design, and complexity analysis.", "credits": 3.0, "target": "CS 210", "level": "200"},
        {"code": "CIS 2300", "title": "Database Management", "desc": "Relational database design, SQL, and transaction management.", "credits": 3.0, "target": "CS 230", "level": "200"},
        {"code": "ENG 1010", "title": "Composition I", "desc": "Expository and analytical writing, grammar, and academic research.", "credits": 3.0, "target": "ENG 101", "level": "100"},
        {"code": "ENG 1020", "title": "Composition II", "desc": "Argumentative research writing and advanced source integration.", "credits": 3.0, "target": "ENG 102", "level": "100"},
        {"code": "ENG 2110", "title": "American Literature I", "desc": "Colonial through Civil War. Puritanism, Romanticism, and pre-war fiction.", "credits": 3.0, "target": "ENG 200", "level": "200"},
        {"code": "BIO 1110", "title": "Principles of Biology I", "desc": "Cell biology, genetics, and evolution. Lab included.", "credits": 4.0, "target": "BIO 101", "level": "100"},
        {"code": "BIO 1120", "title": "Principles of Biology II", "desc": "Diversity of life, plant and animal physiology, and ecology. Lab included.", "credits": 4.0, "target": "BIO 102", "level": "100"},
        {"code": "BIO 2200", "title": "Genetics", "desc": "Mendelian genetics, linkage, molecular genetics, and population genetics.", "credits": 3.0, "target": "BIO 200", "level": "200"},
        {"code": "BIO 2300", "title": "Cell Biology", "desc": "Cell organelles, signal transduction, and cell cycle regulation.", "credits": 3.0, "target": "BIO 210", "level": "200"},
        {"code": "CHM 1110", "title": "General Chemistry I", "desc": "Atomic structure, bonding, stoichiometry, and gases. Lab included.", "credits": 4.0, "target": "CHEM 101", "level": "100"},
        {"code": "CHM 1120", "title": "General Chemistry II", "desc": "Equilibrium, kinetics, thermodynamics, and electrochemistry. Lab included.", "credits": 4.0, "target": "CHEM 102", "level": "100"},
        {"code": "CHM 2210", "title": "Organic Chemistry I", "desc": "Bonding, stereochemistry, alkyl halides, and spectroscopy.", "credits": 4.0, "target": "CHEM 200", "level": "200"},
        {"code": "HIST 1110", "title": "American History I", "desc": "Settlement through Reconstruction. Political and social history.", "credits": 3.0, "target": "HIST 101", "level": "100"},
        {"code": "HIST 1120", "title": "American History II", "desc": "Reconstruction to present. Industrial growth, reform, and war.", "credits": 3.0, "target": "HIST 102", "level": "100"},
        {"code": "PSY 1010", "title": "General Psychology", "desc": "Biological, cognitive, developmental, social, and clinical psychology.", "credits": 3.0, "target": "PSYC 101", "level": "100"},
        {"code": "PSY 2010", "title": "Developmental Psychology", "desc": "Human development from infancy to aging. Cognitive and social development.", "credits": 3.0, "target": "PSYC 210", "level": "200"},
        {"code": "ECON 1010", "title": "Principles of Microeconomics", "desc": "Supply and demand, consumer and producer theory, market structures.", "credits": 3.0, "target": "ECON 101", "level": "100"},
        {"code": "ECON 1020", "title": "Principles of Macroeconomics", "desc": "National income, unemployment, inflation, and fiscal and monetary policy.", "credits": 3.0, "target": "ECON 102", "level": "100"},
        {"code": "COMM 1010", "title": "Public Speaking", "desc": "Preparation and delivery of speeches for academic and professional contexts.", "credits": 3.0, "target": "COMM 101", "level": "100"},
        {"code": "COMM 1020", "title": "Interpersonal Communication", "desc": "Listening, self-disclosure, conflict, and verbal and nonverbal communication.", "credits": 3.0, "target": "COMM 120", "level": "100"},
        {"code": "PHYS 1110", "title": "Physics I", "desc": "Mechanics, kinematics, dynamics, work-energy, and rotational motion. Lab included.", "credits": 4.0, "target": "PHYS 101", "level": "100"},
        {"code": "PHYS 1120", "title": "Physics II", "desc": "Electricity, magnetism, optics, and wave phenomena. Lab included.", "credits": 4.0, "target": "PHYS 102", "level": "100"},
    ],
    "langston_u": [
        {"code": "MA 1113", "title": "College Algebra", "desc": "Review of algebraic concepts, functions, graphing, and systems of equations.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "MA 1513", "title": "Calculus I", "desc": "Limits, derivatives, and integration with applications.", "credits": 3.0, "target": "MATH 150", "level": "200"},
        {"code": "MA 2113", "title": "Calculus II", "desc": "Integration methods, series, and an introduction to differential equations.", "credits": 3.0, "target": "MATH 151", "level": "200"},
        {"code": "MA 2213", "title": "Calculus III", "desc": "Multivariable calculus, vectors, and line integrals.", "credits": 3.0, "target": "MATH 152", "level": "200"},
        {"code": "MA 2423", "title": "Differential Equations", "desc": "First and second-order ODEs, Laplace transforms, and systems.", "credits": 3.0, "target": "MATH 230", "level": "200"},
        {"code": "MA 3013", "title": "Linear Algebra", "desc": "Vectors, matrices, linear transformations, and eigenvalues.", "credits": 3.0, "target": "MATH 220", "level": "200"},
        {"code": "CS 1013", "title": "Introduction to Computing", "desc": "Problem solving and Python programming. Control flow, functions, and basic data structures.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "CS 2013", "title": "Data Structures", "desc": "Arrays, linked lists, trees, and hash tables in C++ or Java.", "credits": 3.0, "target": "CS 210", "level": "200"},
        {"code": "CS 3013", "title": "Algorithms", "desc": "Algorithm design, analysis, and complexity. Dynamic programming and graph algorithms.", "credits": 3.0, "target": "CS 220", "level": "200"},
        {"code": "CS 3213", "title": "Database Systems", "desc": "Relational model, SQL, normalization, and transaction management.", "credits": 3.0, "target": "CS 230", "level": "200"},
        {"code": "ENG 1113", "title": "English Composition I", "desc": "College-level writing, grammar, and critical thinking. Argument and research.", "credits": 3.0, "target": "ENG 101", "level": "100"},
        {"code": "ENG 1213", "title": "English Composition II", "desc": "Research writing and argumentation. Literature and library research.", "credits": 3.0, "target": "ENG 102", "level": "100"},
        {"code": "ENG 2213", "title": "World Literature", "desc": "World literature in translation from ancient to modern. Thematic emphasis.", "credits": 3.0, "target": "ENG 220", "level": "200"},
        {"code": "BI 1104", "title": "General Biology I", "desc": "Cellular biology, genetics, and evolution. Lab included.", "credits": 4.0, "target": "BIO 101", "level": "100"},
        {"code": "BI 1204", "title": "General Biology II", "desc": "Diversity of organisms, ecology, and animal physiology. Lab included.", "credits": 4.0, "target": "BIO 102", "level": "100"},
        {"code": "CH 1104", "title": "General Chemistry I", "desc": "Atoms, molecules, bonding, stoichiometry, and gas laws. Lab included.", "credits": 4.0, "target": "CHEM 101", "level": "100"},
        {"code": "CH 1204", "title": "General Chemistry II", "desc": "Chemical equilibrium, thermodynamics, kinetics, and electrochemistry. Lab included.", "credits": 4.0, "target": "CHEM 102", "level": "100"},
        {"code": "HS 1113", "title": "American History I", "desc": "From colonial settlement to Reconstruction. Political, economic, and social history.", "credits": 3.0, "target": "HIST 101", "level": "100"},
        {"code": "HS 1213", "title": "American History II", "desc": "From Reconstruction to present. Industrialization, reform, and global engagement.", "credits": 3.0, "target": "HIST 102", "level": "100"},
        {"code": "HS 2113", "title": "African American History", "desc": "From African origins to contemporary civil rights. Political and cultural history.", "credits": 3.0, "target": "HIST 220", "level": "200"},
        {"code": "PY 1113", "title": "Introduction to Psychology", "desc": "Survey of psychology: biological, developmental, cognitive, social, and abnormal.", "credits": 3.0, "target": "PSYC 101", "level": "100"},
        {"code": "EC 1113", "title": "Principles of Microeconomics", "desc": "Consumer and producer theory, markets, and market failure.", "credits": 3.0, "target": "ECON 101", "level": "100"},
        {"code": "EC 1213", "title": "Principles of Macroeconomics", "desc": "GDP, unemployment, inflation, monetary and fiscal policy.", "credits": 3.0, "target": "ECON 102", "level": "100"},
        {"code": "PH 1114", "title": "General Physics I", "desc": "Mechanics, thermodynamics, and waves. Calculus-based. Lab included.", "credits": 4.0, "target": "PHYS 101", "level": "100"},
        {"code": "PH 1214", "title": "General Physics II", "desc": "Electricity, magnetism, optics, and modern physics. Lab included.", "credits": 4.0, "target": "PHYS 102", "level": "100"},
        {"code": "SP 1113", "title": "Fundamentals of Speech", "desc": "Public speaking principles, speech preparation, and delivery.", "credits": 3.0, "target": "COMM 101", "level": "100"},
    ],
    "western_governors": [
        {"code": "C955", "title": "Applied Probability and Statistics", "desc": "Probability, distributions, inference, confidence intervals, and hypothesis testing for data-driven decision making.", "credits": 3.0, "target": "MATH 130", "level": "100"},
        {"code": "C958", "title": "Calculus I", "desc": "Limits, differentiation, applications of derivatives, and an introduction to integration.", "credits": 3.0, "target": "MATH 150", "level": "200"},
        {"code": "C960", "title": "Discrete Mathematics II", "desc": "Graph theory, trees, combinatorics, and advanced logic.", "credits": 3.0, "target": "MATH 210", "level": "200"},
        {"code": "C173", "title": "Scripting and Programming — Foundations", "desc": "Basic programming constructs, pseudocode, and introduction to scripting languages.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "C175", "title": "Data Management — Foundations", "desc": "Database concepts, data modeling, relational databases, and SQL.", "credits": 3.0, "target": "CS 230", "level": "200"},
        {"code": "C170", "title": "Data Management — Applications", "desc": "Advanced SQL, stored procedures, and database administration.", "credits": 3.0, "target": "CS 230", "level": "200"},
        {"code": "C779", "title": "Web Development Foundations", "desc": "HTML5, CSS3, accessibility standards, and basic JavaScript.", "credits": 3.0, "target": "CS 115", "level": "100"},
        {"code": "C961", "title": "Ethics in Technology", "desc": "Ethical frameworks, digital privacy, intellectual property, and responsible technology use.", "credits": 3.0, "target": "CS 340", "level": "300"},
        {"code": "C963", "title": "American Politics and the US Constitution", "desc": "Constitutional government, branches of government, federalism, civil liberties, and political participation.", "credits": 3.0, "target": "HIST 200", "level": "200"},
        {"code": "C464", "title": "Introduction to Communication", "desc": "Effective professional communication: verbal and written communication in workplace contexts.", "credits": 3.0, "target": "COMM 110", "level": "100"},
        {"code": "C468", "title": "English Composition I", "desc": "Academic writing, argument construction, and APA format.", "credits": 3.0, "target": "ENG 101", "level": "100"},
        {"code": "C464x", "title": "Business Communication", "desc": "Professional writing, presentations, and workplace communication strategies.", "credits": 3.0, "target": "ENG 115", "level": "100"},
        {"code": "C714", "title": "Business of IT — Project Management", "desc": "Project lifecycle, planning, risk, and stakeholder management using PMBOK.", "credits": 3.0, "target": "CS 260", "level": "300"},
        {"code": "C724", "title": "Information Systems Management", "desc": "IT governance, enterprise architecture, data management, and cybersecurity frameworks.", "credits": 3.0, "target": "CS 340", "level": "300"},
        {"code": "C483", "title": "Principles of Management", "desc": "Management theory, planning, organizing, leading, and controlling. Organizational behavior.", "credits": 3.0, "target": "ECON 101", "level": "100"},
        {"code": "C211", "title": "Global Economics for Business", "desc": "Microeconomic and macroeconomic principles applied to global business contexts.", "credits": 3.0, "target": "ECON 102", "level": "100"},
        {"code": "C957", "title": "Applied Algebra", "desc": "Algebraic structures, polynomial equations, and matrices with applications to computing.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "C255", "title": "Introduction to Geography — Human", "desc": "Global patterns of population, culture, economics, and political geography.", "credits": 3.0, "target": "HIST 110", "level": "100"},
        {"code": "C182", "title": "Introduction to IT", "desc": "Computing hardware, software, networking, cybersecurity, and information systems fundamentals.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "C172", "title": "Network and Security — Foundations", "desc": "OSI model, protocols, IP addressing, and basic network security.", "credits": 3.0, "target": "CS 250", "level": "300"},
    ],
    "ccaf": [
        {"code": "MATH 110", "title": "College Mathematics", "desc": "Practical mathematics: algebra, geometry, statistics, and problem solving for technical careers.", "credits": 3.0, "target": "MATH 110", "level": "100"},
        {"code": "MATH 120", "title": "College Statistics", "desc": "Statistical methods for technical and scientific applications. Probability, estimation, and testing.", "credits": 3.0, "target": "MATH 130", "level": "100"},
        {"code": "MATH 150", "title": "Calculus I", "desc": "Differential calculus with applications to physical systems.", "credits": 3.0, "target": "MATH 150", "level": "200"},
        {"code": "CS 100", "title": "Introduction to Computing", "desc": "Fundamentals of computing, programming logic, and basic Python.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "CS 200", "title": "Information Technology Fundamentals", "desc": "Hardware, software, networking, cybersecurity, and database concepts.", "credits": 3.0, "target": "CS 101", "level": "100"},
        {"code": "CS 250", "title": "Network Fundamentals", "desc": "OSI model, TCP/IP, addressing, routing, switching, and network security.", "credits": 3.0, "target": "CS 250", "level": "300"},
        {"code": "ENG 100", "title": "English Composition", "desc": "College-level writing: expository, analytical, and argumentative essays.", "credits": 3.0, "target": "ENG 101", "level": "100"},
        {"code": "ENG 200", "title": "Technical Writing", "desc": "Technical reports, procedures, manuals, and briefings for military and civilian contexts.", "credits": 3.0, "target": "ENG 115", "level": "100"},
        {"code": "HSS 100", "title": "Introduction to Social Sciences", "desc": "Survey of psychology, sociology, political science, and economics.", "credits": 3.0, "target": "PSYC 101", "level": "100"},
        {"code": "HSS 110", "title": "American History", "desc": "Survey of U.S. history from colonial period to the present. Political and military emphasis.", "credits": 3.0, "target": "HIST 101", "level": "100"},
        {"code": "HSS 120", "title": "World History and Geography", "desc": "Major civilizations, geopolitical regions, and contemporary global issues.", "credits": 3.0, "target": "HIST 110", "level": "100"},
        {"code": "HSS 130", "title": "American Government", "desc": "Constitutional principles, branches of government, civil rights, and national security policy.", "credits": 3.0, "target": "HIST 200", "level": "200"},
        {"code": "SC 100", "title": "Introduction to Physical Science", "desc": "Basic physics, chemistry, and earth science for technical students.", "credits": 3.0, "target": "PHYS 111", "level": "100"},
        {"code": "SC 110", "title": "Physics for Technical Programs", "desc": "Applied physics: mechanics, thermodynamics, electricity, and magnetism for aviation and electronics.", "credits": 3.0, "target": "PHYS 115", "level": "100"},
        {"code": "SC 120", "title": "Chemistry for Technical Programs", "desc": "Applied chemistry: matter, reactions, and materials science for aerospace and maintenance.", "credits": 3.0, "target": "CHEM 101", "level": "100"},
        {"code": "LD 100", "title": "Leadership and Management I", "desc": "Supervisory skills, team dynamics, communication, and Air Force leadership doctrine.", "credits": 3.0, "target": "COMM 220", "level": "200"},
        {"code": "LD 200", "title": "Leadership and Management II", "desc": "Advanced leadership, organizational behavior, and strategic thinking.", "credits": 3.0, "target": "COMM 300", "level": "300"},
        {"code": "EC 100", "title": "Economics and Finance", "desc": "Microeconomic and macroeconomic principles applied to government and defense contexts.", "credits": 3.0, "target": "ECON 101", "level": "100"},
    ],
}

# ---------------------------------------------------------------------------
# Reworded catalog courses
# ---------------------------------------------------------------------------

# Subject prefix and numbering style per institution
_SUBJECTS = {
    "riverside_cc": {"ENG": "ENGL", "BIO": "BIOL"},
    "green_valley_state": {"MATH": "MTH", "CS": "CIS", "PSYC": "PSY", "ECON": "ECO"},
    "langston_u": {
        **{"MATH": "MA", "ENG": "EN", "BIO": "BI", "CHEM": "CH", "HIST": "HS"},
        **{"PSYC": "PY", "ECON": "EC", "PHYS": "PH", "COMM": "SP"},
    },
    "western_governors": {},
    "ccaf": {"MATH": "MAT", "ENG": "ENG", "PSYC": "PSY", "ECON": "EC", "HIST": "HSS"},
}
_QUARTER_SYSTEM = {"green_valley_state"}

_TITLE_RULES: list[tuple[str, list[str]]] = [
    (r"^Introduction to ", ["Intro to ", "Principles of ", "Foundations of ", "Survey of "]),
    (r"^General ", ["Principles of ", "Fundamentals of ", "College "]),
    (r"^Principles of ", ["Introductory ", "Foundations of "]),
    (r"^Advanced ", ["Topics in ", "Upper-Division "]),
    (r"^Senior Seminar in ", ["Capstone: ", "Research Seminar in "]),
    (r" II\b", [" 2", ", Part 2", " (Second Course)"]),
    (r" I\b", [" 1", ", Part 1", " (First Course)"]),
    (r"\bUnited States\b|\bAmerican\b", ["U.S.", "North American"]),
    (r"\bCalculus\b", ["Analytic Geometry and Calculus", "Differential and Integral Calculus"]),
    (r"\bComputer Science\b", ["Computing", "Computer Studies"]),
    (r"\bProgramming\b", ["Coding", "Software Development"]),
    (r"\bAlgorithms\b", ["Algorithm Design"]),
    (r"\bStatistics\b", ["Statistical Methods", "Data Analysis"]),
    (r"\bLiterature\b", ["Literary Studies", "Writers"]),
    (r"\bComposition\b", ["Writing", "Expository Writing"]),
    (r"\bAnatomy and Physiology\b", ["Human Body Systems", "Human A&P"]),
    (r"\bBiology\b", ["Biological Science", "Life Science"]),
    (r"\bAbnormal Psychology\b", ["Psychopathology"]),
    (r"\bPsychology\b", ["Behavioral Science", "Human Behavior"]),
    (r"\bPublic Speaking\b", ["Oral Communication", "Speech"]),
    (r"\bCommunication\b", ["Comm. Studies", "Human Communication"]),
    (r"\bWestern Civilization\b", ["European History"]),
    (r"\bGovernment\b", ["Politics", "Political Institutions"]),
    (r"\bPhysics\b", ["Physical Science", "General Physics"]),
    (r"\bMicroeconomics\b", ["Economics of the Firm and Consumer", "Micro"]),
    (r"\bMacroeconomics\b", ["Economics of the National Economy", "Macro"]),
]


def _reword_title(title: str, rng: random.Random) -> str:
    for pattern, alternatives in _TITLE_RULES:
        if rng.random() < 0.75:
            title = re.sub(pattern, lambda _: rng.choice(alternatives), title)  # noqa: B023
    return title


def _new_code(
    inst_key: str, course: dict, used: set[str], rng: random.Random
) -> str:
    subject = _SUBJECTS[inst_key].get(course["department"], course["department"])
    level = course["level"][0]
    while True:
        code = {
            "riverside_cc": f"{subject} {rng.randint(1, 99)}{rng.choice(['', '', 'A', 'H'])}",
            "green_valley_state": f"{subject} {level}{rng.randint(10, 99)}0",
            "langston_u": f"{subject} {level}{rng.randint(10, 99)}{int(course['credits'])}",
            "western_governors": f"C{rng.randint(100, 999)}",
            "ccaf": f"{subject} {level}{rng.randint(10, 99)}",
        }[inst_key]
        if code not in used:
            used.add(code)
            return code


# ---------------------------------------------------------------------------
# OCR dirty-variant generator
# ---------------------------------------------------------------------------

_OCR_SUBSTITUTIONS = [
    ("0", "O"), ("O", "0"), ("1", "I"), ("I", "1"), ("5", "S"),
    ("rn", "m"), ("cl", "d"), ("li", "h"), ("G", "6"), ("8", "B"),
]


def _make_ocr_dirty(text: str, rng: random.Random) -> str:
    """Make one typical OCR mistake, if the text has a place for it."""
    places = [
        (m.start(), right, wrong)
        for right, wrong in _OCR_SUBSTITUTIONS
        for m in re.finditer(right, text)
    ]
    if not places:
        return text
    start, right, wrong = rng.choice(places)
    return text[:start] + wrong + text[start + len(right) :]


# ---------------------------------------------------------------------------
# Courses with no counterpart in the catalog: (code, title, description, credits, decision)
# ---------------------------------------------------------------------------

_NO_EQUIVALENT = [
    ("QR 101", "Quantitative Reasoning", "Mathematical reasoning for everyday decisions, data interpretation, and logical thinking.", 3.0, "gen_ed"),
    ("PHIL 105", "Critical Thinking", "Informal logic, argument analysis, fallacy identification, and evidence evaluation.", 3.0, "gen_ed"),
    ("NSCI 110", "The Natural World", "Survey of physical and life science concepts for non-majors.", 3.0, "gen_ed"),
    ("HUM 120", "Global Awareness", "International cultures, history, and global issues, with emphasis on civic literacy.", 3.0, "gen_ed"),
    ("HUM 101", "Humanities Through the Arts", "Music, painting, film, and theatre as forms of human expression.", 3.0, "gen_ed"),
    ("SOC 101", "Society and Culture", "Social institutions, groups, inequality, and cultural change.", 3.0, "gen_ed"),
    ("REL 110", "World Religions", "Beliefs and practices of major religious traditions.", 3.0, "gen_ed"),
    ("GEOG 100", "People and Places", "Human settlement, regions, maps, and migration.", 3.0, "gen_ed"),
    ("HLTH 130", "Health and Wellness", "Physical and mental health, nutrition, stress management, and disease prevention.", 3.0, "generic_elective"),
    ("TECH 200", "Applied Technology", "Technology in society, digital tools, and emerging technologies.", 3.0, "generic_elective"),
    ("IDS 210", "Research and Inquiry", "Question formulation, source evaluation, and presenting findings across disciplines.", 3.0, "generic_elective"),
    ("IDS 301", "Interdisciplinary Studies", "Students complete a project bridging two fields.", 3.0, "generic_elective"),
    ("LDR 201", "Leadership Seminar", "Leadership styles, team motivation, and ethical decision making.", 3.0, "generic_elective"),
    ("BUS 110", "Introduction to Business", "Management, marketing, finance, and entrepreneurship at an introductory level.", 3.0, "generic_elective"),
    ("ART 115", "Studio Practices", "Drawing and mixed media with weekly critique.", 3.0, "generic_elective"),
    ("PE 120", "Lifetime Fitness", "Personal training plans and participation in group exercise.", 1.0, "generic_elective"),
    ("CAR 220", "Professional Development Seminar", "Career readiness, resumes, and interview practice.", 1.0, "denied"),
    ("FYE 100", "First-Year Experience", "Campus resources, study skills, and time management.", 1.0, "denied"),
    ("MATH 015", "Arithmetic Review", "Whole numbers, fractions, and decimals. Developmental course, not for degree credit.", 3.0, "denied"),
    ("READ 020", "Reading Skills", "Vocabulary and comprehension. Developmental course, not for degree credit.", 3.0, "denied"),
    ("AUTO 105", "Brake and Suspension Service", "Inspection and repair of brake and suspension systems in the shop.", 4.0, "denied"),
    ("WELD 101", "Welding Practice", "Shielded metal arc welding positions and shop safety.", 4.0, "denied"),
    ("COOP 190", "Work Experience", "Supervised employment. Credit is based on hours worked.", 2.0, "denied"),
    ("TEST 001", "Orientation to Testing", "Preparation for placement examinations.", 0.5, "denied"),
]

_GRADE_POOL_PASSING = ["A", "A-", "B+", "B", "B-", "C+", "C", "C-"]
_GRADE_POINTS = [4.0, 3.7, 3.3, 3.0, 2.7, 2.3, 2.0, 1.7]
_TERM_POOL = ["Fall", "Spring", "Summer"]
_YEARS = [2020, 2021, 2022, 2023, 2024, 2025]

ROWS_PER_INSTITUTION = 200
OCR_DIRTY_PER_INSTITUTION = 10
LOOKUP_PER_INSTITUTION = 35  # the other courses have to be matched on their content


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

def _institution_courses(
    inst_key: str, templates: list[dict], rng: random.Random
) -> tuple[list[dict], list[dict]]:
    """Distinct courses of one institution: (with a catalog equivalent, without one)."""
    by_code = {c["course_code"]: c for c in CATALOG}
    matched = [
        {**t, "origin": "handwritten"} for t in templates if t.get("target") in by_code
    ]
    used = {t["code"] for t in templates} | {c[0] for c in _NO_EQUIVALENT}
    covered = {t["target"] for t in matched}
    for course in CATALOG:
        if course["course_code"] not in covered:
            matched.append({
                "code": _new_code(inst_key, course, used, rng),
                "title": _reword_title(course["title"], rng),
                "desc": None,
                "credits": course["credits"],
                "target": course["course_code"],
                "level": course["level"],
                "origin": "reworded",
            })
    # Descriptions are missing equally often here, so that having one is no hint
    described = set(rng.sample(_NO_EQUIVALENT, round(
        len(_NO_EQUIVALENT) * sum(c["desc"] is not None for c in matched) / len(matched)
    )))
    unmatched = [
        {"code": code, "title": title,
         "desc": desc if (code, title, desc, credits, decision) in described else None,
         "credits": credits, "target": "", "level": "unknown", "origin": "no_equivalent", "decision": decision}
        for code, title, desc, credits, decision in _NO_EQUIVALENT
    ]
    return matched, unmatched


def generate(seed: int = 42) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Return (catalog, transcripts, articulation_entries, ground_truth)."""
    transcripts: list[dict] = []
    articulation: list[dict] = []
    ground_truth: list[dict] = []

    for inst_key, templates in _SENDING_TEMPLATES.items():
        rng = random.Random(f"{seed}:{inst_key}")
        matched, unmatched = _institution_courses(inst_key, templates, rng)

        in_lookup = {
            c["code"]: c for c in rng.sample(matched, LOOKUP_PER_INSTITUTION)
        }
        for code, course in in_lookup.items():
            articulation.append({
                "institution_key": inst_key,
                "sending_code": code,
                "receiving_code": course["target"],
                "confidence": 1.0,
                "source": "transfer_agreement",
                "notes": f"Established equivalency — {inst_key}",
            })

        # Every course once, then some again as taken by other students
        repeats = rng.sample(matched, ROWS_PER_INSTITUTION - len(matched) - len(unmatched))
        courses = matched + unmatched + repeats
        dirty: dict[int, tuple[str, str]] = {}
        for i in rng.sample(range(len(matched)), len(matched)):
            original = (matched[i]["code"], matched[i]["title"])
            misread = tuple(_make_ocr_dirty(text, rng) for text in original)
            if misread != original:
                dirty[i] = misread
            if len(dirty) == OCR_DIRTY_PER_INSTITUTION:
                break
        order = list(range(len(courses)))
        rng.shuffle(order)

        for i in order:
            course = courses[i]
            row_id = str(uuid.uuid5(_ROW_NAMESPACE, f"{seed}:{inst_key}:{i}"))
            quarter = inst_key in _QUARTER_SYSTEM
            grade = rng.randrange(len(_GRADE_POOL_PASSING))
            row = {
                "row_id": row_id,
                "institution_key": inst_key,
                "course_code": course["code"],
                "title": course["title"],
                "description": course["desc"],
                "credits_raw": course["credits"] * 1.5 if quarter else course["credits"],
                "credits_normalized": course["credits"],
                "credit_system": "quarter" if quarter else "semester",
                "grade": _GRADE_POOL_PASSING[grade],
                "grade_normalized": _GRADE_POINTS[grade],
                "term": rng.choice(_TERM_POOL),
                "term_year": rng.choice(_YEARS),
                "course_level": course["level"],
                "source": "born_digital_pdf",
                "field_confidences": {
                    "course_code": 0.97, "title": 0.97, "credits_raw": 0.97, "grade": 0.97,
                },
                "anomaly_flags": [],
            }
            if i in dirty:
                row["course_code"], row["title"] = dirty[i]
                row["source"] = "ocr_tesseract"
                row["field_confidences"] = {
                    "course_code": round(rng.uniform(0.72, 0.88), 3),
                    "title": round(rng.uniform(0.75, 0.90), 3),
                    "credits_raw": 0.95,
                    "grade": round(rng.uniform(0.80, 0.95), 3),
                }
                row["anomaly_flags"] = ["low_ocr_confidence"]
            transcripts.append(row)
            ground_truth.append({
                "row_id": row_id,
                "expected_decision": course.get("decision", "direct_equivalent"),
                "expected_receiving_code": course["target"],
                "origin": course["origin"],
                "in_lookup_table": course["code"] in in_lookup,
                "ocr_dirty": i in dirty,
            })

    return list(CATALOG), transcripts, articulation, ground_truth


def _write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Transfer Credit AI demo data")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent.parent / "generated")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    catalog, transcripts, articulation, ground_truth = generate(seed=args.seed)

    for name, rows in (("catalog.json", catalog), ("transcripts.json", transcripts)):
        (args.output_dir / name).write_text(
            json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"  {name}: {len(rows):,} rows")
    for name, rows in (("articulation.csv", articulation), ("ground_truth.csv", ground_truth)):
        _write_csv(args.output_dir / name, rows)
        print(f"  {name}: {len(rows):,} rows")
    print(f"Written to {args.output_dir}")


if __name__ == "__main__":
    main()
