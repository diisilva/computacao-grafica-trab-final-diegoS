# Enhanced Sphere Tracing

**Trabalho 3.1 e 3.2 - Tópicos Especiais em Computação Gráfica**

**Autores do trabalho:** Miruna Onofrei e Diego Silva

## 1. Artigo escolhido

**Nome do artigo:** Enhanced Sphere Tracing  
**Autores do artigo:** Benjamin Keinert, Henry Schäfer, Johann Korndörfer, Urs Ganse e Marc Stamminger  
**Publicação:** STAG: Smart Tools and Apps for Graphics - Eurographics Italian Chapter Conference, 2014  
**DOI:** https://doi.org/10.2312/stag.20141233

## 2. O que é o artigo

O artigo **Enhanced Sphere Tracing** apresenta melhorias para o algoritmo clássico de **Sphere Tracing**, uma técnica de renderização usada para encontrar a interseção entre raios e superfícies implícitas representadas por **Signed Distance Functions (SDFs)**.

No Sphere Tracing clássico, cada raio lançado pela câmera avança no espaço usando como tamanho do passo a distância estimada até a superfície mais próxima. Essa abordagem é segura quando a função de distância é bem definida, mas pode exigir muitas iterações, principalmente em regiões com objetos distantes, silhuetas complexas ou raios que apenas tangenciam a geometria.

O artigo propõe melhorias para resolver problemas de desempenho e qualidade visual, incluindo:

1. **Over-relaxation sphere tracing**: usa um passo maior que o tradicional para acelerar a marcha do raio.
2. **Fallback conservativo**: detecta quando o passo relaxado pode ter ultrapassado uma superfície e volta para o método conservativo.
3. **Screen-space aware intersection point selection**: escolhe o melhor ponto de interseção com base no erro projetado na tela.
4. **Dynamic epsilon para self-intersection**: calcula um deslocamento local para raios secundários, reduzindo problemas numéricos.
5. **Fixed-point discontinuity reduction**: reduz artefatos de descontinuidade no ponto final encontrado pelo marching.
6. **Otimização para objetos convexos com bounding volumes**: limita a região de busca para reduzir marcha em espaço vazio ou no interior de objetos convexos.

## 3. Motivo da escolha

O artigo foi escolhido por estar diretamente ligado a vários temas centrais de Computação Gráfica:

- representação de superfícies implícitas;
- ray tracing e ray casting;
- renderização em tempo real;
- programação em GPU com shaders;
- iluminação e sombreamento;
- controle de erro numérico;
- otimização de desempenho em algoritmos gráficos.

Além disso, o tema permite uma implementação visual e interativa. Isso facilita a apresentação em seminário, porque o algoritmo pode ser demonstrado ao vivo, com comparação entre a versão clássica e a versão aprimorada.

## 4. Como o trabalho se alinha à disciplina de Computação Gráfica

O trabalho se alinha à disciplina porque aborda tanto a parte teórica quanto a parte prática da geração de imagens 3D.

Do ponto de vista teórico, o artigo trabalha com:

- interseção raio-superfície;
- funções implícitas;
- funções de distância assinada;
- critérios de convergência;
- erro em espaço de tela;
- problemas de self-intersection;
- otimização geométrica.

Do ponto de vista prático, a implementação envolve:

- uma janela OpenGL criada em Python;
- execução do algoritmo no Fragment Shader;
- cálculo de normais por gradiente finito;
- iluminação Phong;
- sombra suave;
- ambient occlusion aproximado;
- comparação visual entre algoritmos;
- heatmap de iterações para análise de desempenho.

## 5. Área de implementação do artigo

A área principal é **renderização 3D baseada em ray casting de superfícies implícitas**.

O artigo está relacionado às seguintes subáreas:

- Computação Gráfica 3D;
- Renderização em tempo real;
- Ray tracing/ray casting;
- Superfícies implícitas;
- Signed Distance Functions;
- Programação em GPU;
- Algoritmos geométricos.

## 6. O que foi implementado

O script `enhanced_sphere_tracing_full.py` implementa uma demonstração didática das principais ideias do artigo.

| Técnica | Status | Observação |
|---|---:|---|
| Sphere Tracing clássico | Implementado | Usado como baseline visual. |
| Over-relaxation | Implementado | Usa `omega` controlável entre `1.00` e `1.95`. |
| Fallback conservativo | Implementado | Usa o critério baseado em `(radius + previousRadius) < stepLength`, alinhado ao Listing 2 do artigo. |
| Screen-space intersection selection | Implementado | Guarda o candidato com menor erro `radius / t`. |
| Dynamic epsilon | Adaptado | O artigo aplica a refração; no código a ideia é aplicada ao raio secundário de sombra. |
| Fixed-point discontinuity reduction | Implementado | Executa três iterações de refinamento após o marching. |
| Bounding volume convexo | Demonstração parcial | O modo `B` usa uma esfera de bounding para limitar a marcha em um objeto convexo. |
| Path tracing/global illumination | Não implementado | Fora do escopo do trabalho; a proposta aqui é demonstrar o algoritmo central. |

## 7. Arquivos do trabalho

- `enhanced_sphere_tracing_full.py`  
  Script principal em Python + PyOpenGL + GLSL.

- `relatorio_enhanced_sphere_tracing_melhorado.html`  
  Relatório/apresentação em HTML, estruturado conforme o enunciado do professor.

- `README_enhanced_sphere_tracing.md`  
  Este arquivo, com descrição completa do trabalho, artigo, implementação e instruções de execução.

- `enhanced_sphere_tracing.pdf`  
  Artigo-base usado para o relatório e implementação.

## 8. Dependências

### Python

Recomendado usar Python 3.10 ou superior.

Instale as dependências:

```bash
pip install PyOpenGL PyOpenGL_accelerate
```

### Linux, Ubuntu ou WSL com suporte gráfico

```bash
sudo apt update
sudo apt install freeglut3-dev
```

### Windows

No Windows, normalmente basta instalar as dependências Python:

```powershell
pip install PyOpenGL PyOpenGL_accelerate
```

Em algumas máquinas pode ser necessário instalar FreeGLUT separadamente ou usar uma distribuição Python que já tenha suporte a OpenGL/GLUT.

## 9. Como executar

Na pasta onde está o arquivo, execute:

```bash
python enhanced_sphere_tracing_full.py
```

O programa abrirá uma janela OpenGL renderizando a cena em tempo real.

## 10. Controles da aplicação

| Tecla | Ação |
|---|---|
| `C` ou `R` | Alterna a comparação lado a lado: clássico à esquerda, enhanced à direita. |
| `H` | Alterna o heatmap de iterações. |
| `M` | Ativa/desativa a métrica de screen-space. |
| `F` | Ativa/desativa fixed-point iteration. |
| `E` | Ativa/desativa dynamic epsilon nos raios secundários de sombra. |
| `B` | Ativa/desativa a demonstração com bounding volume convexo. |
| `+` / `-` | Aumenta/diminui o fator de relaxação `omega`. |
| `W` / `S` | Move a luz para cima/baixo no eixo Y. |
| `A` / `D` | Move a luz para esquerda/direita no eixo X. |
| Setas | Movem a luz nos eixos X/Z. |
| `ESC` | Fecha a aplicação. |

## 11. Sugestão de apresentação em seminário

Uma sequência recomendada para apresentar o trabalho:

1. Explicar o problema: renderizar superfícies implícitas com SDF.
2. Explicar o Sphere Tracing clássico.
3. Mostrar por que ele pode ser lento ou gerar artefatos.
4. Apresentar as melhorias do artigo.
5. Abrir a implementação.
6. Mostrar a comparação lado a lado.
7. Ativar o heatmap de iterações.
8. Alterar o valor de `omega` para mostrar o efeito da relaxação.
9. Ligar/desligar screen-space metric, fixed-point e dynamic epsilon.
10. Finalizar com as limitações e conclusões.

## 12. Limitações da implementação

A implementação não tenta reproduzir integralmente todas as cenas e experimentos do artigo original. O objetivo é acadêmico e didático: demonstrar a lógica central do algoritmo e suas melhorias mais importantes.

As principais limitações são:

- a cena é própria, não é a cena original do artigo;
- o path tracer citado no artigo não foi implementado;
- a técnica de dynamic epsilon foi adaptada para sombra, não para refração;
- a otimização com bounding volume convexo foi implementada como demonstração isolada;
- a comparação de desempenho é visual, por heatmap de iterações, e não uma medição formal em milissegundos.

Essas limitações não invalidam o trabalho, porque o enunciado permite implementar a totalidade ou parte do artigo. Aqui foi implementada uma parte significativa e defensável das técnicas centrais.

## 13. Conclusão

O artigo **Enhanced Sphere Tracing** mostra como uma técnica de renderização baseada em SDF pode ser otimizada sem abandonar sua flexibilidade. O Sphere Tracing clássico é simples e robusto, mas pode ser melhorado com estratégias de controle de erro, relaxação, refinamento e bounding volumes.

A implementação desenvolvida neste trabalho demonstra essas ideias em uma aplicação interativa. Ela permite comparar o método clássico com a versão aprimorada, observar o impacto do número de iterações e ligar ou desligar técnicas específicas. Dessa forma, o trabalho atende ao enunciado da disciplina e fornece uma base prática para discutir o artigo em seminário.
