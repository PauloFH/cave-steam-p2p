# cave-steam-p2p

[English](README.md)

Multiplayer peer-to-peer para jogos feitos na [Cave Engine](https://unidaystudio.itch.io/cave-engine) usando lobbies da Steam, convites de amigos e a rede de relay da Steam. Os jogadores criam e entram em partidas sem abrir portas no roteador e sem servidor dedicado.

```python
import steamp2p

session = steamp2p.Session()
session.lobby.create(max_members=4)

# a cada frame
for event in session.update():
    if isinstance(event, steamp2p.MemberJoined):
        session.messages.send(event.steam_id, b"bem-vindo")

for message in session.messages.receive():
    print(message.sender, message.data)
```

## Por quê

O módulo `cave.steam` que vem com a Cave cobre conquistas e o overlay, e o `cave.network` é um cliente/servidor ENet puro que conecta por IP e porta. Nenhum dos dois oferece lobby, convite de amigos ou travessia de NAT, que é o que um jogo "para jogar com os amigos" precisa.

O `steamp2p` chama a API flat em C do Steamworks via `ctypes` e oferece:

- **Lobbies**: criar, entrar, sair, dados do lobby, lista de membros e dono.
- **Convites**: abrir o diálogo de convite do overlay, entrar quando um convite é aceito e entrar quando o jogo é aberto a partir de um convite (`+connect_lobby`).
- **Mensagens**: pacotes confiáveis ou não confiáveis em canais numerados via `ISteamNetworkingMessages`, com relay da Steam quando a conexão direta não é possível.

## Requisitos

- Cave Engine para Windows. Desenvolvido na 1.6.4, que embute o CPython 3.7.4.
- Cliente da Steam aberto e logado.
- `steam_api64.dll` do seu próprio download do [Steamworks SDK](https://partner.steamgames.com/doc/sdk) (`redistributable_bin/win64`). Os termos da Valve não permitem que este repositório distribua esse arquivo.
- Um App ID da Steam. O App ID `480` (Spacewar) serve para desenvolvimento.
- Python 3.8+ na sua máquina para rodar o instalador.

## Instalação

A Cave traz um Python enxuto, sem `ctypes`. O instalador baixa o pacote embeddable oficial do Python 3.7.4 no python.org, confere o SHA-256 dele e se a sua Cave embute o mesmo build do Python, e copia só `_ctypes`, `ctypes` e `struct` junto com o pacote `steamp2p`:

```bash
python tools/install_runtime.py install --cave "C:/cave" \
    --steam-library "C:/sdk/redistributable_bin/win64/steam_api64.dll" \
    --app-id 480
```

O `--app-id` grava o `steam_appid.txt` ao lado do editor para a Steam saber qual jogo está rodando durante o desenvolvimento. Não distribua esse arquivo no build final.

Arquivos que já existiam e não foram criados pelo instalador, como um `steam_appid.txt` seu, só são substituídos com `--overwrite`. Todo arquivo adicionado pelo instalador fica registrado, então dá para remover tudo com:

```bash
python tools/install_runtime.py uninstall --cave "C:/cave"
```

### Jogos exportados

O **Build Windows Game** da Cave copia só os arquivos soltos da pasta `Lib` e deixa a pasta `DLLs` de fora, então o jogo exportado ficaria sem `ctypes` e `steamp2p`. Rode o `bundle` na pasta exportada depois de cada build:

```bash
python tools/install_runtime.py bundle --build "MeuProjeto/Bin/Win64/Meu Jogo" --app-id 480
```

A `steam_api64.dll` já é copiada pela exportação. O `--app-id` serve só para abrir o build fora da Steam durante os testes; distribua o jogo sem o `steam_appid.txt`.

## Uso na Cave

[`examples/cave/SteamLobby.py`](examples/cave/SteamLobby.py) é um componente completo: H cria um lobby, I abre o overlay de convite, Espaço manda um ping para todos. Crie um script Python no projeto com esse conteúdo e adicione o componente `SteamLobby` a uma entidade.

O padrão para qualquer jogo:

1. Crie uma única `steamp2p.Session` quando o jogo começa e chame `shutdown()` quando termina. Só pode existir uma sessão ativa por processo.
2. Chame `session.update()` uma vez por frame e reaja aos eventos que ele devolve.
3. Chame `session.messages.receive()` uma vez por frame para cada canal que você usa.

### Jogadores andando juntos

[`examples/cave/SteamPlayers.py`](examples/cave/SteamPlayers.py) estende os controles de lobby com replicação dos jogadores. Cada jogo simula o próprio jogador com a física de personagem da Cave e envia o resultado, posição no mundo, direção e animação atual, 20 vezes por segundo num canal não confiável. Os outros jogadores aparecem como cópias animadas da malha do jogador local, suavizadas entre um pacote e outro, com um colisor de caixa para os jogadores se esbarrarem. O colisor fica fantasma até os dois se afastarem uma vez, para que jogadores que nascem no mesmo lugar não se lancem para o alto.

Dois detalhes da API da Cave que o exemplo contorna: `cave.Quaternion(a, b, c, d)` recebe o `w` primeiro, então os quaternions são montados campo a campo, e o corpo rígido é adicionado como `"RigidBodyComponent"`.

### Eventos

`Session.update()` devolve uma lista destes eventos:

- `LobbyCreated(lobby_id)` e `LobbyCreateFailed(result)`
- `LobbyEntered(lobby_id)` e `LobbyEnterFailed(lobby_id, response)`
- `MemberJoined(lobby_id, steam_id)` e `MemberLeft(lobby_id, steam_id, state_change)`
- `InviteAccepted(lobby_id, friend_id)`: a sessão entra sozinha no lobby, a menos que tenha sido criada com `auto_join_invites=False`
- `PeerSessionFailed(steam_id, end_reason, debug)`

### Mensagens

- `send(steam_id, data, reliable=True, channel=0)` diz se a Steam aceitou o pacote.
- `broadcast(data, reliable=True, channel=0)` envia para todos os outros membros do lobby e diz quantos envios foram aceitos.
- `receive(channel=0, limit=64)` devolve objetos `Message(sender, data, channel)`.

As mensagens são `bytes` de até 512 KiB. Você serializa o estado do jogo; o módulo `struct` fica disponível depois da instalação. Use mensagens não confiáveis para estado frequente, como posições, e confiáveis para eventos que precisam chegar.

Sessões P2P só são aceitas de membros do lobby atual, e a sessão de um membro é fechada quando ele sai.

## Testando sem um segundo PC

[`examples/headless_peer.py`](examples/headless_peer.py) é um jogador de console que cria ou entra num lobby e responde toda mensagem. Rode em outra máquina com outra conta Steam:

```bash
PYTHONPATH=src python examples/headless_peer.py --join <id do lobby> --library ./libsteam_api.so
```

A biblioteca roda em qualquer CPython 3.7+ no Windows ou Linux, e é isso que permite o peer de console.

## Desenvolvimento

```bash
python tests/run.py                                              # Python do sistema
python tools/cave_python.py --stdlib tests/run.py                # dentro do Python 3.7.4 da Cave
python tools/cave_python.py --path src tests/cave_runtime_check.py   # só com os módulos que a Cave traz
```

O `tools/cave_python.py` carrega o `python37.dll` da Cave fora do editor, então a suíte roda no mesmo interpretador que os jogos usam. A checagem de runtime falha se o pacote passar a depender de um módulo da biblioteca padrão que a Cave não traz.

## Estado

Verificado:

- Criação de lobby, dados do lobby e lista de membros dentro do editor da Cave 1.6.4.
- Entrada, mensagens e respostas entre um PC Windows na Cave e um notebook Linux rodando o peer de console, em redes diferentes (internet de casa e hotspot 5G), sem VPN entre eles.
- Layouts dos callbacks no Windows (pack 8) e no Linux (pack 4).
- O diálogo de convite do overlay aberto por um componente da Cave no editor, e o jogador convidado entrando sozinho depois de aceitar o convite na Steam.
- Um jogo exportado pelo **Build Windows Game** e completado com o `bundle`: lobby, convite pelo overlay, entrada automática e mensagens.
- Dois jogadores andando juntos com o `SteamPlayers`: o jogo Windows exportado num PC e o mesmo build num notebook Linux pelo Proton da Steam, cada um vendo o outro animado, virado para o lado certo e com colisão.

Ainda não verificado:

- Abrir o jogo a partir de um convite com ele fechado (`+connect_lobby`).
- Usar `steamp2p` junto com o `cave.steam` no mesmo jogo.

Ainda não suportado: jogos rodando na versão Linux da Cave. Ela embute o Python 3.10 de forma estática sem exportar a API em C do Python, então não consegue carregar o `_ctypes` nem nenhum outro módulo compilado. Jogadores no Linux podem rodar o build Windows pelo Proton, que foi como o teste acima rodou.

Comportamento conhecido: o cliente da Steam no Linux às vezes imprime `steamnetworkingsockets_internal.h (769) : !IsLocked()` quando uma sessão P2P começa. A mensagem vem de dentro da Steam, aparece também com um script mínimo que não usa esta biblioteca, e as mensagens continuam chegando.

## Licença

MIT. Steamworks é marca registrada da Valve Corporation; este projeto não tem vínculo com a Valve nem com a Uniday Studio.
