# Histórico do método

A versão sobe quando muda uma regra de contagem, normalização ou recorte. Base nova não muda a versão.
Releases com um quarto número (ex.: 2026.11.1.1) trazem mudança de código, página ou rotina sem mudar o método.

## 2026.11.1.4 (27/12/2026) · método continua 2026.11.1
Correção no nome das faixas de peso e no texto sobre cadastro. Nenhuma contagem por faixa mudou.
- Faixas de peso: "Até 250 g" contava só quem declara menos de 250 g, e "Acima de 25 kg" incluía quem declara 25 kg exatos. Os nomes passam a ser "Abaixo de 250 g" e "25 kg ou mais", na página e nos JSON.
- Número que faltava: os registros com 250 g exatos (50.501 na base de 25/12/2026) ganham linha própria na página, no `llms.txt` e em `csv/peso.csv`. Somados aos 53.075 abaixo de 250 g, são 103.576 aeronaves de até 250 g, 51,6% do cadastro. A página dizia 53.075 (26,5%).
- JSON das edições: campos novos `peso_250g_exatos` e `peso_ate_250g`. As edições em `dados/` foram regravadas com os nomes certos e os dois campos, e os arquivos de movimento com os nomes certos. Os totais e as demais contagens são os mesmos. **Quem lê a chave `Ate 250 g` ou `Acima de 25 kg` precisa trocar o nome.** A partir da edição de 25/12/2026, o movimento traz também `novos_250g_exatos`.
- `csv/resumo.csv`: `aeronaves_ate_250g` e `pct_ate_250g` agora incluem os 250 g exatos; entrou `aeronaves_250g_exatos`.
- Regra do cadastro: a página dizia que desde 1º de julho de 2026 todo drone precisa de registro, independente do peso. Está errado. A ANAC dispensa do cadastro o drone de até 250 g em voo de até 120 metros e à vista do piloto (RBAC 100, 100.1(e)). O que passou a valer para o drone leve foi o pedido de autorização no SARPAS, do DECEA (ICA 100-40, arts. 19 e 53), e o SARPAS puxa a aeronave do SISANT.
- `obs_peso.py`, novo: nomes e cortes das faixas num lugar só, usados pela apuração, pelo movimento e pela página. `obs-peso-250.json` guarda a quantidade com 250 g exatos em cada base.

## 2026.11.1.3 (26/12/2026) · método continua 2026.11.1
Edições de 23/11 a 25/12/2026, checksums e melhorias da página. Nenhuma regra de contagem mudou.
- Edições de 23/11, 30/11, 07/12, 14/12, 22/12 e 25/12/2026 em `dados/`, com os arquivos de movimento de cada uma, copiadas do que está publicado na página. O SHA-256 dos arquivos de origem dessas seis bases, da ANAC e do MAPA, está em `checksums.txt`. As edições de 22/12 e 25/12 usaram o mesmo arquivo do MAPA (de 20/12/2026), baixado duas vezes, por isso o hash se repete.
- Texto da página: a resposta do topo dizia que o número "conta só cadastro vigente". O total sempre foi o de registros no arquivo da ANAC, que ainda traz alguns vencidos (114 nas bases de 22/12 e de 25/12/2026). O texto agora diz isso e mostra a quantidade; a nota da série e a metodologia foram ajustadas do mesmo jeito. Nenhuma contagem mudou.
- `llms.txt` da página, novo: resumo em texto (Markdown) com o total, as perguntas e respostas, a série mensal, modelos, empresas por estado, peso, limites do dado e como citar. O `obs_build.py` gera a cada edição, com os mesmos dados da página, e a rotina publica junto e passa pela varredura de e-mail e telefone.
- Perguntas frequentes: entraram "Qual estado tem mais drones no Brasil?" e "Quantos cadastros de drone vencem nos próximos 12 meses?". A resposta sobre drones sem cadastro deixou de dizer que todo registro do arquivo é vigente.
- Página: o texto não salta mais quando as fontes carregam (fontes de reserva com a mesma métrica e pré-carregamento), o ícone do site foi declarado e os números por região no mapa ganharam contraste nos dois temas.

## 2026.11.1.2 (21/11/2026) · método continua 2026.11.1
Mudanças de página, código e rotina feitas entre 18 e 21/11/2026. Nenhuma regra de contagem mudou.
- Topo da página: a resposta direta deixou de ser uma caixa colorida e virou texto com um fio fino em cima. Ao lado do total entrou um gráfico de abertura em dois painéis com o mesmo eixo de meses. Em cima, os cadastros vigentes acumulados pelo mês de emissão, numa curva monótona (não inventa pico nem vale entre dois meses), com destaque na fatia emitida a partir do mês em que a curva passa da metade. Embaixo, as emissões de cada mês, com o pico marcado e o mês corrente vazado, porque está incompleto. O título do gráfico sai dos próprios dados. A animação de entrada é só CSS e não roda para quem pede menos movimento no sistema; o detalhe de cada mês aparece ao passar o mouse ou tocar.
- `obs_card.py`, novo: gera a cada edição o cartão de compartilhamento (`og:image`, 1200x630) e o selo `selo.png`. O cartão leva a data da base no nome, porque rede social e CDN guardam imagem pela URL; o selo tem URL fixa e cache curto. A página ganhou o bloco "Use este número no seu site", com a frase pronta (com link) e o código do selo.
- Planilhas CSV das tabelas principais em `csv/`: resumo, série mensal, vencimentos, empresas por UF, modelos, fabricantes, ramos e peso. Separador `;`, vírgula decimal e a data da base numa coluna. Elas também entram no `distribution` do Dataset.
- JSON-LD: `datePublished` no Dataset, autor com o mesmo `@id` de pessoa do resto do site, ORCID em `identifier` e `sameAs` (e com link no item "Quem apura" da metodologia) e o cartão em `image`. O sitemap passou a dizer frequência semanal.
- Links: a seção de entradas e saídas aponta para o boletim mais recente, achado pela API pública do WordPress do site (se a API falhar, vale um boletim fixo). As seções agro apontam para os posts do cruzamento ANAC x MAPA e do mapa por município.
- Acessibilidade: as tabelas da seção Agro ganharam `<caption>`. O ramo aparece com acento na tela ("Agrícola / pulverização"); a chave no JSON não mudou.
- Rotina: sobem também `og/`, `selo.png`, `csv/` e o `.htaccess` da pasta (cache curto do selo e dos CSV). Cartões com mais de 35 dias são apagados no servidor, e a varredura de e-mail e telefone antes de publicar passou a incluir os CSV.
- Correção no build: o embrulho dos gráficos de seção casava qualquer `</svg>` e abria um `</div>` a mais quando a página ganhava outro SVG. Agora só embrulha os SVG de gráfico.

## 2026.11.1.1 (17/11/2026) · método continua 2026.11.1
- Rotina passa de mensal para semanal (toda segunda). A ANAC atualiza o arquivo do SISANT várias vezes por mês; a rotina só publica quando a base é mais nova que a da página. As entradas e saídas continuam na janela fixa de cerca de 30 dias.
- Página: o título fica em até ~61 caracteres para o nome do Observatório não ser cortado no resultado de busca; pergunta frequente nova ("Qual o drone mais vendido do Brasil?"), respondida com o modelo mais cadastrado e o aviso de que o SISANT não registra venda; nome na trilha de navegação do JSON-LD; textos dizem "toda semana".

## 2026.11.1 (14/11/2026)
- Seção Agro, nova: drones agrícolas da ANAC cruzados com o registro de aviação agrícola do MAPA (SIPEAGRO, dados abertos) e com a área plantada da PAM 2025 do IBGE. Drone agrícola é o cadastro vigente com ramo agrícola ou de pulverização, ou com modelo de pulverizador declarado em outro ramo (2 kg ou mais). O casamento é drone a drone pelos 9 dígitos do número (PS no MAPA, PP na ANAC). Scripts novos: `obs_mapa_baixa.py`, `obs_agro.py`, `obs_agro_html.py`; referências fixas em `obs-agro-ref/`. O resultado entra no bloco `agro` do JSON da edição, com versão própria em `meta.versao_metodo_agro`.
- Privacidade na seção Agro: só agregados. Município com 1 ou 2 operadores (ou empresas) vira a faixa "1 a 2" e só aparece pelo nome com zero ou 3 ou mais. O CSV do MAPA, que tem e-mail, telefone e nome de pessoa física, nunca é publicado nem versionado; entra só o SHA-256 em `checksums.txt`. O script varre o JSON antes de gravar e a rotina varre a página antes de publicar.
- Onze checagens próprias da seção Agro; se uma falha, a página sai sem a seção, nunca com número errado.
- A pergunta "quantos drones agrícolas" passa a usar a regra da seção (ramo + modelo de pulverizador, só vigente). Antes contava só o ramo (14.210 na base de 01/11/2026), e a página ficaria com dois números para a mesma coisa.
- Snapshot do arquivo do MAPA a cada execução da rotina, porque ele não tem data por linha. A série do lado do MAPA começa em 14/11/2026.
- Rotina: a conferência depois de publicar lia o `dateModified` da página, que desde 02/11 é a data de processamento. Com base e processamento em dias diferentes, a rotina publicava e acusava falha. Agora lê o `version` do Dataset, que é a data da base. O backup do servidor não é mais sobrescrito quando a mesma base é reprocessada.
- Página (apresentação, sem mudar contagem): barra inferior no celular com quatro atalhos e o botão Explorar, que abre a lista de todas as seções, agora com as quatro seções agro (a barra entrou no código em 30/10); título e H1 em forma de pergunta, resposta direta no topo, perguntas frequentes geradas dos dados, JSON-LD com WebPage, Dataset, FAQPage e BreadcrumbList, e `sitemap.xml` gerado no build com a data real (02/11).
- As edições de 13/11 e 14/11/2026 já trazem o bloco `agro` (método agro 2026.11.1), mas o campo `versao_metodo` delas ainda diz 2026.10.1, porque a apuração do SISANT rodou antes da troca do rótulo. A contagem do SISANT não mudou entre as duas versões. A partir da próxima base, o campo sai como 2026.11.1.

## 2026.10.1 (30/10/2026)
- Entradas e saídas passam a usar janela fixa de cerca de 30 dias: a base atual contra a base arquivada de 28 a 32 dias antes (a mais próxima de 30, se não houver). Antes eram as duas últimas bases, com janelas de 12 a 28 dias que não se comparavam entre edições. A página mostra as datas e o número de dias; o JSON de movimento registra `janela_alvo_dias` e `janela_ajustada`. Seção renomeada para "O que entrou e o que saiu em N dias".

## 2026.09.2 (21/09/2026)
- Comparação entre bases pelo `CODIGO_AERONAVE` (`obs_diff.py`): código novo, renovação, saída, recadastro por número de série. Nova seção "O que entrou e o que saiu entre duas bases".
- Checagens de consistência antes de publicar (10 regras; qualquer falha aborta).
- Rótulos revisados para dizer o que foi contado: "aeronaves em nome de CPF", "modelos mais cadastrados no SISANT", "UF do endereço cadastral do CNPJ", "dados consolidados".
- Metadados de versão no JSON (`processado_em`, `versao_metodo`, `historico_metodo`, `checagens`, `licenca`) e edições datadas publicadas em `dados/`.
- JSON-LD Dataset com `distribution`, `version`, `isAccessibleForFree`, `measurementTechnique`.

## 2026.09.1 (20/09/2026)
- Snapshot de cada base guardado, para que a série histórica não dependa da memória do cadastro.
- Modelos colapsados por família; códigos internos de fábrica decifrados pela própria base (≥ 80% de concordância, alvo não pode ser razão social).
- Redesign editorial da página (fontes locais, tema escuro próprio, sem JavaScript).

## 2026.08.1 (05/08/2026)
- Primeira apuração pública: série mensal por `DATA_VALIDADE − 24 meses`, UF via CNPJ na Receita, ramos de atividade agrupados, curva de concentração da frota empresarial, prefixos PP/PR/PS.
