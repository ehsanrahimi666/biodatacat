"""Write inst/extdata/groups.csv, the dictionary of names understood by bd_search().

Each row maps a name (alias) to catalogue groups (several separated by "|"; "*" for all entries), the related
groups searched with `related = TRUE`, a text pattern for names of single species (`pattern`) and a text pattern
that narrows a group to the entries that mention a part of it (`narrow`), such as seabirds among birds. Patterns
are Perl-compatible regular expressions matched without regard to case against titles and descriptions.

Usage: python data-raw/groups.py PACKAGE_DIR
"""
import csv
import pathlib
import re
import sys

INSECT_REL = "pollinators|other_insects|multi_taxon"
INV_REL = "other_invertebrates|multi_taxon"

# alias, group, related, narrow pattern (None: the whole group)
ROWS = [
    # mammals
    ("mammals", "mammals", "multi_taxon", None),
    ("mammal", "mammals", "multi_taxon", None),
    ("mammalia", "mammals", "multi_taxon", None),
    ("rodents", "mammals", "multi_taxon",
     r"\b(rodents?|rodentia|mice|mouse|rats?|voles?|squirrels?|gerbils?|hamsters?|lemmings?|chipmunks?|marmots?|"
     r"beavers?|porcupines?|capybaras?|jerboas?|dormice|dormouse|muskrats?|gophers?|agoutis?|chinchillas?|"
     r"guinea pigs?|murid\w*|cricetid\w*|sciurid\w*)\b"),
    ("bats", "mammals", "multi_taxon",
     r"\b((?-i:(?!BATS?\b))bats?|chiroptera\w*|flying fox(es)?|pipistrell\w*|myotis|rhinolophus|vespertilion\w*|"
     r"pteropod\w*)\b"),
    ("primates", "mammals", "multi_taxon",
     r"\b(primates?|monkeys?|apes?|lemurs?|chimpanzees?|gorillas?|orang-?utans?|macaques?|baboons?|gibbons?|"
     r"marmosets?|tamarins?|capuchins?|colobus|galagos?|loris(es)?|tarsiers?|bonobos?|macaca|pan troglodytes)\b"),
    ("deer", "mammals", "multi_taxon",
     r"\b((?-i:(?!DEER\b))deer|cervids?|cervidae|elk|moose|reindeer|caribou|roe|wapiti|muntjacs?|cervus|odocoileus|rangifer|alces|"
     r"capreolus)\b"),
    ("whales", "mammals", "multi_taxon",
     r"\b(whales?(?! sharks?)|cetaceans?|cetacea|mysticet\w*|odontocet\w*|humpbacks?|orcas?|belugas?|narwhals?|megaptera|"
     r"balaen\w*|physeter)\b"),
    ("dolphins", "mammals", "multi_taxon",
     r"\b(dolphins?|porpoises?|delphin\w*|tursiops|phocoen\w*|cetaceans?|cetacea|odontocet\w*)\b"),
    ("ungulates", "mammals", "multi_taxon",
     r"\b(ungulates?|deer|cervids?|antelopes?|bovids?|cattle|cows?|sheep|goats?|horses?|zebras?|giraffes?|camels?|"
     r"pigs?|boars?|bison|buffalo(es)?|gazelles?|ibex|elk|moose|reindeer|caribou|rhinos?|rhinoceros(es)?|hippos?|"
     r"hippopotam\w*|tapirs?|wildebeest|equids?|suids?|artiodactyl\w*|perissodactyl\w*)\b"),
    ("carnivores", "mammals", "multi_taxon",
     r"\b(carnivores?|carnivora|lions?|tigers?|leopards?|jaguars?|cheetahs?|pumas?|cougars?|lynx|bobcats?|wolf|"
     r"wolves|coyotes?|jackals?|fox|foxes|bears?|otters?|badgers?|weasels?|stoats?|minks?|martens?|wolverines?|"
     r"hyenas?|hyaenas?|mongooses?|civets?|seals?|sea lions?|walrus(es)?|raccoons?|skunks?|felids?|canids?|"
     r"mustelids?|ursids?|pinnipeds?|panthera|canis|ursus|vulpes)\b"),
    ("marine mammals", "mammals", "multi_taxon",
     r"\b(marine mammals?|whales?(?! sharks?)|dolphins?|porpoises?|seals?|sea lions?|walrus(es)?|manatees?|dugongs?|"
     r"sea otters?|cetaceans?|cetacea|pinnipeds?|sirenians?|polar bears?)\b"),
    ("seals", "mammals", "multi_taxon",
     r"\b(seals?|pinnipeds?|phocid\w*|otariid\w*|sea lions?|fur seals?|elephant seals?|walrus(es)?)\b"),
    ("elephants", "mammals", "multi_taxon",
     r"\b(elephants?(?! (seals?|shrews?|fish(es)?))|loxodonta|elephas|proboscide\w*)\b"),
    ("bears", "mammals", "multi_taxon", r"\b(bears?|ursids?|ursus|polar bears?|grizzl(y|ies)|pandas?)\b"),
    ("big cats", "mammals", "multi_taxon",
     r"\b(big cats?|lions?|tigers?|leopards?|jaguars?|cheetahs?|snow leopards?|pumas?|cougars?|panthera)\b"),
    ("wolves", "mammals", "multi_taxon", r"\b(wolf|wolves|canis lupus|grey wolf|gray wolf)\b"),
    ("otters", "mammals", "multi_taxon", r"\b(otters?|lutra|enhydra|lontra)\b"),
    ("shrews", "mammals", "multi_taxon", r"\b(shrews?|soricid\w*|sorex|crocidura)\b"),
    ("livestock", "mammals|birds", "multi_taxon",
     r"\b(livestock|cattle|cows?|dairy|sheep|goats?|pigs?|swine|horses?|poultry|chickens?|broilers?|grazing animals?|"
     r"herds?)\b"),
    ("cattle", "mammals", "multi_taxon", r"\b(cattle|cows?|bovine|bos taurus|bos indicus|dairy|beef|calves|steers?)\b"),
    # birds
    ("birds", "birds", "multi_taxon", None),
    ("bird", "birds", "multi_taxon", None),
    ("avian", "birds", "multi_taxon", None),
    ("aves", "birds", "multi_taxon", None),
    ("songbirds", "birds", "multi_taxon",
     r"\b(songbirds?|passerines?|passeriform\w*|warblers?|sparrows?|finch(es)?|thrush(es)?|tits?|chickadees?|"
     r"flycatchers?|swallows?|larks?|wrens?|starlings?|blackbirds?|robins?|buntings?|pipits?|wagtails?|crows?|"
     r"ravens?|jays?|magpies?|corvids?)\b"),
    ("seabirds", "birds", "multi_taxon",
     r"\b((?<!sbe )sea-?birds?(?! (electronics|scientific|ctds?|sbe|sensors?|instruments?))|albatross(es)?|petrels?|"
     r"shearwaters?|gulls?|terns?|puffins?|gannets?|boob(y|ies)|cormorants?|shags?|penguins?|auks?|guillemots?|"
     r"murres?|frigatebirds?|skuas?|kittiwakes?|pachyptila|procellari\w*|larids?|alcids?|sulids?)\b"),
    ("shorebirds", "birds", "multi_taxon",
     r"\b(shorebirds?|waders?|sandpipers?|plovers?|curlews?|godwits?|dunlins?|(?<!root-)(?<!root )knots?|stints?|oystercatchers?|"
     r"avocets?|stilts?|turnstones?|snipes?|phalaropes?|lapwings?|redshanks?|greenshanks?|charadri\w*|scolopac\w*)\b"),
    ("waterbirds", "birds", "multi_taxon",
     r"\b(waterbirds?|water birds?|waterfowl|wildfowl|ducks?|geese|goose|swans?|herons?|egrets?|cranes?|rails?|"
     r"coots?|grebes?|loons?|divers?|flamingos?|storks?|ibis(es)?|spoonbills?|pelicans?|cormorants?|shorebirds?|"
     r"waders?|anatid\w*|ardeid\w*)\b"),
    ("waterfowl", "birds", "multi_taxon",
     r"\b(waterfowl|wildfowl|ducks?|geese|goose|swans?|teals?|mallards?|eiders?|wigeons?|pintails?|anatid\w*|"
     r"anseriform\w*)\b"),
    ("raptors", "birds", "multi_taxon",
     r"\b(raptors?|birds? of prey|eagles?|hawks?|falcons?|kestrels?|harriers?|kites?|buzzards?|vultures?|condors?|"
     r"ospreys?|owls?|accipitri\w*|falconi\w*|strigi\w*)\b"),
    ("owls", "birds", "multi_taxon", r"\b(owls?|strigi\w*|tyto|bubo|strix|athene)\b"),
    ("penguins", "birds", "multi_taxon", r"\b(penguins?|sphenisc\w*|aptenodytes|pygoscelis|eudyptes)\b"),
    ("parrots", "birds", "multi_taxon", r"\b(parrots?|parakeets?|macaws?|cockatoos?|lorikeets?|psittac\w*)\b"),
    ("hummingbirds", "birds", "multi_taxon", r"\b(hummingbirds?|trochil\w*)\b"),
    ("poultry", "birds", "multi_taxon", r"\b(poultry|chickens?|hens|broilers?|gallus|domestic fowl|(?-i:turkeys?)|meleagris)\b"),
    # reptiles
    ("reptiles", "reptiles", "multi_taxon", None),
    ("reptile", "reptiles", "multi_taxon", None),
    ("reptilia", "reptiles", "multi_taxon", None),
    ("lizards", "reptiles", "multi_taxon",
     r"\b(lizards?|geckos?|skinks?|iguanas?|anoles?|anolis|varanus|chameleons?|agamids?|lacert\w*|sauria)\b"),
    ("snakes", "reptiles", "multi_taxon",
     r"\b(snakes?|serpents?|vipers?|(?<!in )(?<!using )(?<!with )pythons?(?! (code|scripts?|packages?|librar(y|ies)|"
     r"implementation|software|version|programs?|notebooks?|modules?|[0-9]))|boas?|cobras?|rattlesnakes?|colubrids?|"
     r"elapids?|viperids?|serpentes|"
     r"ophidia\w*)\b"),
    ("turtles", "reptiles", "multi_taxon",
     r"\b(turtles?|testudin\w*|terrapins?|chelonians?|chelonia\w*|sea turtles?|tortoises?)\b"),
    ("sea turtles", "reptiles", "multi_taxon",
     r"\b(sea turtles?|marine turtles?|chelonia mydas|caretta|dermochelys|eretmochelys|lepidochelys|natator)\b"),
    ("tortoises", "reptiles", "multi_taxon", r"\b(tortoises?|testudinid\w*|gopherus|geochelone|chelonoidis)\b"),
    ("crocodiles", "reptiles", "multi_taxon",
     r"\b(crocodiles?|crocodil\w*|alligators?|caimans?|gharials?|crocodylia\w*)\b"),
    ("squamates", "reptiles", "multi_taxon", r"\b(squamat\w*|lizards?|snakes?|geckos?|skinks?|amphisbaen\w*)\b"),
    # amphibians
    ("amphibians", "amphibians", "multi_taxon", None),
    ("amphibian", "amphibians", "multi_taxon", None),
    ("amphibia", "amphibians", "multi_taxon", None),
    ("frogs", "amphibians", "multi_taxon",
     r"\b(frogs?|tree ?frogs?|bullfrogs?|anura\w*|ranids?|hylids?|rana|lithobates)\b"),
    ("toads", "amphibians", "multi_taxon", r"\b(toads?|bufo\w*|anura\w*)\b"),
    ("salamanders", "amphibians", "multi_taxon",
     r"\b(salamanders?|caudata|urodel\w*|(?-i:(?!NEWTS?\b))newts?|axolotls?|plethodon\w*|ambystom\w*)\b"),
    ("newts", "amphibians", "multi_taxon",
     r"\b((?-i:(?!NEWTS?\b))newts?|triturus|salamandrid\w*|notophthalmus|taricha|lissotriton)\b"),
    ("anurans", "amphibians", "multi_taxon", r"\b(anura\w*|frogs?|toads?)\b"),
    ("caecilians", "amphibians", "multi_taxon", r"\b(caecilians?|gymnophiona)\b"),
    # fishes
    ("fish", "fishes", "multi_taxon", None),
    ("fishes", "fishes", "multi_taxon", None),
    ("teleosts", "fishes", "multi_taxon", None),
    ("actinopterygii", "fishes", "multi_taxon", None),
    ("sharks", "fishes", "multi_taxon",
     r"\b(sharks?(?! (slough|river|creek|lake)\b)|selachi\w*|carcharhin\w*|lamnid\w*|elasmobranch\w*)\b"),
    ("rays", "fishes", "multi_taxon",
     r"\b(stingrays?|manta rays?|eagle rays?|electric rays?|guitarfish(es)?|sawfish(es)?|skates?|batoid\w*|rajid\w*|"
     r"myliobat\w*|dasyatid\w*)\b"),
    ("reef fish", "fishes", "multi_taxon", r"\b((coral )?reef(-associated)? fish(es)?)\b"),
    ("elasmobranchs", "fishes", "multi_taxon",
     r"\b(elasmobranch\w*|sharks?(?! (slough|river|creek|lake)\b)|stingrays?|manta rays?|skates?|batoid\w*|"
     r"chondrichthy\w*)\b"),
    ("salmon", "fishes", "multi_taxon",
     r"\b(salmon(s|ids?|idae)?|salmo|oncorhynchus|smolts?|trout|arctic chars?|salvelinus)\b"),
    ("trout", "fishes", "multi_taxon", r"\b(trout|salmo trutta|oncorhynchus mykiss|salvelinus)\b"),
    ("tuna", "fishes", "multi_taxon", r"\b(tunas?|thunnus|katsuwonus|scombrid\w*)\b"),
    ("cod", "fishes", "multi_taxon", r"\b((?<!cape )cod|gadus|gadid\w*)\b"),
    ("eels", "fishes", "multi_taxon", r"\b(eels?|anguilla\w*)\b"),
    ("carp", "fishes", "multi_taxon", r"\b(carps?|cyprinid\w*|cyprinus)\b"),
    ("freshwater fish", "fishes", "multi_taxon",
     r"\b(freshwater fish(es)?|river fish(es)?|lake fish(es)?|stream fish(es)?)\b"),
    ("fisheries", "*", "",
     r"\b(fisher(y|ies)|(?<!electro-)(?<!electro )fishing|catch(es)?|landings?|stock assessments?|by-?catch)\b"),
    ("aquaculture", "*", "",
     r"\b(aquacultur\w*|fish farm\w*|mariculture|hatcher(y|ies)|fish culture)\b"),
    # bees
    ("bees", "bees", INSECT_REL, None),
    ("bee", "bees", INSECT_REL, None),
    ("apoidea", "bees", INSECT_REL, None),
    ("anthophila", "bees", INSECT_REL, None),
    ("bumblebees", "bees", INSECT_REL, r"\b(bumble ?bees?|bombus)\b"),
    ("honeybees", "bees", INSECT_REL,
     r"\b(honey ?bees?|apis|apicultur\w*|beekeep\w*|hives?|apiar\w*|colon(y|ies) loss(es)?)\b"),
    ("honey bees", "bees", INSECT_REL,
     r"\b(honey ?bees?|apis|apicultur\w*|beekeep\w*|hives?|apiar\w*|colon(y|ies) loss(es)?)\b"),
    ("wild bees", "bees", INSECT_REL,
     r"\b(wild bees?|solitary bees?|native bees?|bumble ?bees?|bombus|osmia|andrena|megachil\w*|halict\w*|"
     r"lasioglossum|stingless bees?)\b"),
    ("solitary bees", "bees", INSECT_REL,
     r"\b(solitary bees?|osmia|andrena|megachil\w*|halict\w*|lasioglossum|colletes|trap nests?)\b"),
    ("stingless bees", "bees", INSECT_REL,
     r"\b(stingless bees?|meliponin\w*|melipona|trigona|tetragonula|scaptotrigona)\b"),
    # butterflies and moths
    ("butterflies", "butterflies_moths", INSECT_REL,
     r"\b(butterfl(y|ies)|rhopalocera|papilion\w*|nymphalid\w*|lycaenid\w*|pierid\w*|hesperiid\w*|danaus|"
     r"lepidoptera\w*)\b"),
    ("butterfly", "butterflies_moths", INSECT_REL,
     r"\b(butterfl(y|ies)|rhopalocera|papilion\w*|nymphalid\w*|lycaenid\w*|pierid\w*|hesperiid\w*|danaus|"
     r"lepidoptera\w*)\b"),
    ("moths", "butterflies_moths", INSECT_REL,
     r"\b(moths?|heterocera|noctuid\w*|geometrid\w*|sphingid\w*|tortricid\w*|pyralid\w*|erebid\w*|saturniid\w*|"
     r"lepidoptera\w*|caterpillars?)\b"),
    ("moth", "butterflies_moths", INSECT_REL,
     r"\b(moths?|heterocera|noctuid\w*|geometrid\w*|sphingid\w*|tortricid\w*|pyralid\w*|erebid\w*|saturniid\w*|"
     r"lepidoptera\w*|caterpillars?)\b"),
    ("lepidoptera", "butterflies_moths", INSECT_REL, None),
    ("caterpillars", "butterflies_moths", INSECT_REL, r"\b(caterpillars?|larva(e|l)?|lepidopteran larvae)\b"),
    # beetles
    ("beetles", "beetles", "other_insects|multi_taxon", None),
    ("beetle", "beetles", "other_insects|multi_taxon", None),
    ("coleoptera", "beetles", "other_insects|multi_taxon", None),
    ("dung beetles", "beetles", "other_insects|multi_taxon", r"\b(dung beetles?|scarab\w*|onthophagus)\b"),
    ("ground beetles", "beetles", "other_insects|multi_taxon", r"\b(ground beetles?|carabid\w*)\b"),
    ("ladybirds", "beetles", "other_insects|multi_taxon",
     r"\b(ladybirds?|ladybugs?|lady beetles?|coccinellid\w*|harmonia axyridis)\b"),
    ("weevils", "beetles", "other_insects|multi_taxon", r"\b(weevils?|curculionid\w*)\b"),
    ("bark beetles", "beetles", "other_insects|multi_taxon",
     r"\b(bark beetles?|scolytin\w*|ips typographus|dendroctonus)\b"),
    # other insects
    ("insects", "other_insects", "bees|butterflies_moths|beetles|pollinators|multi_taxon", None),
    ("insect", "other_insects", "bees|butterflies_moths|beetles|pollinators|multi_taxon", None),
    ("insecta", "other_insects", "bees|butterflies_moths|beetles|pollinators|multi_taxon", None),
    ("ants", "other_insects", "multi_taxon",
     r"\b(ants|ant (species|communit(y|ies)|assemblages?|colon(y|ies)|nests?)|formicid\w*|myrmec\w*)\b"),
    ("wasps", "other_insects", "bees|multi_taxon",
     r"\b((?-i:(?!WASP\b))wasps?|vespid\w*|hornets?|parasitoids?|ichneumon\w*|braconid\w*|chalcid\w*|sawfl(y|ies)|"
     r"yellowjackets?)\b"),
    ("flies", "other_insects", "pollinators|multi_taxon",
     r"\b(fl(y|ies)|diptera\w*|hoverfl(y|ies)|syrphid\w*|drosophila|fruit ?fl(y|ies)|tephritid\w*|midges?|"
     r"chironomid\w*|mosquito(es)?|culicid\w*|black ?fl(y|ies)|simuliid\w*|sand ?fl(y|ies)|tsetse|muscid\w*|"
     r"blow ?fl(y|ies)|calliphorid\w*|crane ?fl(y|ies)|tipulid\w*)\b"),
    ("diptera", "other_insects", "pollinators|multi_taxon",
     r"\b(fl(y|ies)|diptera\w*|hoverfl(y|ies)|syrphid\w*|drosophila|fruit ?fl(y|ies)|tephritid\w*|midges?|"
     r"chironomid\w*|mosquito(es)?|culicid\w*|black ?fl(y|ies)|simuliid\w*|sand ?fl(y|ies)|tsetse|muscid\w*|"
     r"blow ?fl(y|ies)|calliphorid\w*|crane ?fl(y|ies)|tipulid\w*)\b"),
    ("hoverflies", "other_insects", "pollinators|multi_taxon", r"\b(hover ?fl(y|ies)|syrphid\w*|flower ?fl(y|ies))\b"),
    ("hymenoptera", "other_insects", "bees|multi_taxon",
     r"\b(hymenoptera\w*|ants|(?-i:(?!WASP\b))wasps?|sawfl(y|ies)|parasitoids?|formicid\w*|vespid\w*)\b"),
    ("dragonflies", "other_insects", "multi_taxon",
     r"\b(dragonfl(y|ies)|damselfl(y|ies)|odonat\w*|anisoptera|zygoptera)\b"),
    ("grasshoppers", "other_insects", "multi_taxon",
     r"\b(grasshoppers?|locusts?|crickets?|katydids?|bush-?crickets?|orthoptera\w*|acridid\w*)\b"),
    ("aphids", "other_insects", "multi_taxon", r"\b(aphids?|aphidid\w*|greenfl(y|ies)|aphis)\b"),
    ("termites", "other_insects", "multi_taxon", r"\b(termites?|isoptera|termitid\w*)\b"),
    ("mosquitoes", "other_insects", "multi_taxon", r"\b(mosquito(es)?|culicid\w*|anopheles|aedes|culex)\b"),
    ("true bugs", "other_insects", "multi_taxon",
     r"\b(hemiptera\w*|true bugs?|heteroptera|aphids?|cicadas?|leafhoppers?|planthoppers?|psyllids?|"
     r"whitefl(y|ies)|scale insects?)\b"),
    ("hemiptera", "other_insects", "multi_taxon",
     r"\b(hemiptera\w*|true bugs?|heteroptera|aphids?|cicadas?|leafhoppers?|planthoppers?|psyllids?|"
     r"whitefl(y|ies)|scale insects?)\b"),
    ("cicadas", "other_insects", "multi_taxon", r"\b(cicadas?|cicadid\w*)\b"),
    ("mayflies", "other_insects", "multi_taxon", r"\b(mayfl(y|ies)|ephemeroptera)\b"),
    ("stoneflies", "other_insects", "multi_taxon", r"\b(stonefl(y|ies)|plecoptera)\b"),
    ("caddisflies", "other_insects", "multi_taxon", r"\b(caddisfl(y|ies)|trichoptera)\b"),
    ("aquatic insects", "other_insects", "other_invertebrates|multi_taxon",
     r"\b(aquatic insects?|mayfl(y|ies)|stonefl(y|ies)|caddisfl(y|ies)|ephemeroptera|plecoptera|trichoptera|"
     r"chironomid\w*|odonat\w*|water beetles?)\b"),
    ("fleas", "other_insects", "multi_taxon", r"\b(fleas?|siphonaptera)\b"),
    ("lice", "other_insects", "multi_taxon", r"\b(lice|louse|phthiraptera)\b"),
    ("cockroaches", "other_insects", "multi_taxon", r"\b(cockroach(es)?|blattodea)\b"),
    ("pests", "other_insects|beetles|butterflies_moths|arachnids", "multi_taxon",
     r"\b(pests?|crop pests?|agricultural pests?|pest insects?|insect pests?|pest control)\b"),
    # arachnids
    ("arachnids", "arachnids", INV_REL, None),
    ("spiders", "arachnids", INV_REL,
     r"\b(spiders?|araneae|araneid\w*|lycosid\w*|salticid\w*|linyphiid\w*)\b"),
    ("spider", "arachnids", INV_REL,
     r"\b(spiders?|araneae|araneid\w*|lycosid\w*|salticid\w*|linyphiid\w*)\b"),
    ("mites", "arachnids", INV_REL, r"\b(mites?|acari\w*|oribatid\w*|varroa|tetranychus|phytoseiid\w*)\b"),
    ("scorpions", "arachnids", INV_REL, r"\b(scorpions?|scorpiones)\b"),
    ("ticks", "arachnids", INV_REL, r"\b(ticks|tick (species|abundance|surveys?)|ixod\w*|argasid\w*)\b"),
    ("harvestmen", "arachnids", INV_REL, r"\b(harvestmen|opiliones)\b"),
    # crustaceans
    ("crustaceans", "crustaceans", INV_REL, None),
    ("crabs", "crustaceans", INV_REL, r"\b(crabs?|brachyura\w*|decapod\w*|callinectes|carcinus)\b"),
    ("shrimps", "crustaceans", INV_REL,
     r"\b((?-i:(?!SHRIMP\b))shrimps?|prawns?|caridea\w*|penaeid\w*|litopenaeus|penaeus)\b"),
    ("krill", "crustaceans", INV_REL, r"\b(krill|euphausi\w*)\b"),
    ("copepods", "crustaceans", INV_REL,
     r"\b(copepods?|copepoda|calanus|calanoid\w*|cyclopoid\w*|harpacticoid\w*)\b"),
    ("amphipods", "crustaceans", INV_REL, r"\b(amphipods?|amphipoda|gammarid\w*)\b"),
    ("isopods", "crustaceans", INV_REL, r"\b(isopods?|isopoda|woodlice|woodlouse)\b"),
    ("lobsters", "crustaceans", INV_REL, r"\b(lobsters?|homarus|panulirus|nephrops)\b"),
    ("crayfish", "crustaceans", INV_REL, r"\b(crayfish(es)?|procambarus|astacid\w*|pacifastacus)\b"),
    ("barnacles", "crustaceans", INV_REL, r"\b(barnacles?|cirriped\w*|balanus)\b"),
    # molluscs
    ("molluscs", "molluscs", INV_REL, None),
    ("mollusks", "molluscs", INV_REL, None),
    ("snails", "molluscs", INV_REL, r"\b(snails?|gastropods?|gastropoda|slugs?|helix)\b"),
    ("slugs", "molluscs", INV_REL, r"\b(slugs?|arion|deroceras|limax)\b"),
    ("bivalves", "molluscs", INV_REL,
     r"\b(bivalv\w*|(?-i:(?!CLAM\b))clams?|mussels?|oysters?|scallops?|cockles?|unionid\w*)\b"),
    ("mussels", "molluscs", INV_REL, r"\b(mussels?|mytilus|unionid\w*|dreissena)\b"),
    ("oysters", "molluscs", INV_REL, r"\b(oysters?|crassostrea|ostrea|magallana)\b"),
    ("cephalopods", "molluscs", INV_REL,
     r"\b(cephalopods?|cephalopoda|squids?|octopus\w*|cuttlefish(es)?|nautilus)\b"),
    ("squids", "molluscs", INV_REL, r"\b(squids?|loligo|illex|dosidicus|teuthid\w*|doryteuthis)\b"),
    ("octopuses", "molluscs", INV_REL, r"\b(octopus\w*|octopod\w*)\b"),
    # cnidarians
    ("cnidarians", "cnidarians", INV_REL, None),
    ("corals", "cnidarians", INV_REL,
     r"\b(corals?|scleractin\w*|anthozoa\w*|octocorals?|gorgonians?|acropora|porites|pocillopora)\b"),
    ("coral", "cnidarians", INV_REL,
     r"\b(corals?|scleractin\w*|anthozoa\w*|octocorals?|gorgonians?|acropora|porites|pocillopora)\b"),
    ("jellyfish", "cnidarians", INV_REL,
     r"\b(jellyfish(es)?|(?-i:(?!MEDUSA\b))medusa\w*|scyphozoa\w*|hydrozoa\w*|cubozoa\w*|siphonophor\w*)\b"),
    ("sea anemones", "cnidarians", INV_REL, r"\b(sea anemones?|actiniaria\w*)\b"),
    # other invertebrates
    ("invertebrates", "other_invertebrates",
     "other_insects|bees|butterflies_moths|beetles|arachnids|crustaceans|molluscs|cnidarians|multi_taxon", None),
    ("macroinvertebrates", "other_invertebrates", "other_insects|crustaceans|molluscs|multi_taxon",
     r"\b(macro-?invertebrates?|benthic invertebrates?|aquatic invertebrates?|macrobenth\w*|macrozoobenth\w*)\b"),
    ("nematodes", "other_invertebrates", "multi_taxon", r"\b(nematodes?|nematoda|roundworms?)\b"),
    ("earthworms", "other_invertebrates", "multi_taxon", r"\b(earthworms?|lumbric\w*|oligochaet\w*|megadril\w*)\b"),
    ("worms", "other_invertebrates", "multi_taxon",
     r"\b((?-i:(?!WoRMS\b|WORMS\b))worms?|annelids?|polychaet\w*|oligochaet\w*|earthworms?|leech(es)?|nemert\w*|flatworms?|"
     r"platyhelminth\w*)\b"),
    ("polychaetes", "other_invertebrates", "multi_taxon", r"\b(polychaet\w*|bristle ?worms?)\b"),
    ("leeches", "other_invertebrates", "multi_taxon", r"\b(leech(es)?|hirudine\w*)\b"),
    ("sponges", "other_invertebrates", "multi_taxon", r"\b(sponges?|porifera|demospong\w*)\b"),
    ("echinoderms", "other_invertebrates", "multi_taxon",
     r"\b(echinoderm\w*|sea urchins?|urchins?|starfish(es)?|sea stars?|sea cucumbers?|holothur\w*|brittle stars?|"
     r"ophiur\w*|crinoids?|feather stars?)\b"),
    ("sea urchins", "other_invertebrates", "multi_taxon", r"\b(sea urchins?|urchins?|echinoid\w*|strongylocentrotus)\b"),
    ("zooplankton", "other_invertebrates", "crustaceans|cnidarians|multi_taxon",
     r"\b(\w*zooplankton|copepods?|krill|euphausi\w*|chaetognath\w*|appendicular\w*|salps?)\b"),
    ("benthos", "other_invertebrates", "crustaceans|molluscs|multi_taxon",
     r"\b(\w*benthos|benthic (invertebrates?|fauna|communit(y|ies)|assemblages?)|meiofauna|infauna|epifauna)\b"),
    ("soil fauna", "other_invertebrates", "arachnids|other_insects|multi_taxon",
     r"\b(soil (fauna|invertebrates?|arthropods?|animals?)|mesofauna|macrofauna|earthworms?|springtails?|"
     r"collembola\w*|oribatid\w*|enchytrae\w*)\b"),
    ("springtails", "other_invertebrates", "multi_taxon", r"\b(springtails?|collembola\w*)\b"),
    ("millipedes", "other_invertebrates", "multi_taxon",
     r"\b(myriapod\w*|centipedes?|millipedes?|chilopoda|diplopoda)\b"),
    ("centipedes", "other_invertebrates", "multi_taxon",
     r"\b(myriapod\w*|centipedes?|millipedes?|chilopoda|diplopoda)\b"),
    ("tardigrades", "other_invertebrates", "multi_taxon", r"\b(tardigrad\w*|water bears?)\b"),
    ("rotifers", "other_invertebrates", "multi_taxon", r"\b(rotifer\w*)\b"),
    ("bryozoans", "other_invertebrates", "multi_taxon", r"\b(bryozoa\w*|moss animals?)\b"),
    # vascular plants
    ("plants", "vascular_plants", "multi_taxon", None),
    ("plant", "vascular_plants", "multi_taxon", None),
    ("vegetation", "vascular_plants", "multi_taxon", None),
    ("flora", "vascular_plants", "multi_taxon", None),
    ("flowering plants", "vascular_plants", "multi_taxon", None),
    ("angiosperms", "vascular_plants", "multi_taxon", None),
    ("trees", "vascular_plants", "multi_taxon",
     r"\b(trees?|tree species|woody (plants?|species)|forest inventor(y|ies)|tree-?rings?|tree rings?|"
     r"dendro\w*|timber)\b"),
    ("grasses", "vascular_plants", "multi_taxon",
     r"\b((?-i:(?!GRASS\b))grass(es)?(?! gis)|poaceae|graminoids?|gramineae)\b"),
    ("ferns", "vascular_plants", "multi_taxon", r"\b(ferns?|pteridophyt\w*|polypodi\w*|lycophyt\w*|lycopods?)\b"),
    ("orchids", "vascular_plants", "multi_taxon", r"\b(orchids?|orchidaceae)\b"),
    ("conifers", "vascular_plants", "multi_taxon",
     r"\b(conifers?|coniferous|pinaceae|pines?|pinus|spruces?|picea|firs?|abies|larch(es)?|larix|cedrus|"
     r"junipers?|juniperus|gymnosperms?)\b"),
    ("pines", "vascular_plants", "multi_taxon", r"\b(pines?|pinus)\b"),
    ("oaks", "vascular_plants", "multi_taxon", r"\b(oaks?|quercus)\b"),
    ("eucalypts", "vascular_plants", "multi_taxon", r"\b(eucalypt\w*|corymbia)\b"),
    ("palms", "vascular_plants", "multi_taxon", r"\b(palms?|arecaceae|palmae)\b"),
    ("cacti", "vascular_plants", "multi_taxon", r"\b(cact(i|us|uses)|cactaceae)\b"),
    ("mangroves", "vascular_plants", "multi_taxon", r"\b(mangroves?|rhizophora|avicennia)\b"),
    ("seagrasses", "vascular_plants", "multi_taxon",
     r"\b(sea ?grass(es)?|zostera|posidonia|thalassia|halophila|cymodocea)\b"),
    ("macrophytes", "vascular_plants", "multi_taxon",
     r"\b(macrophytes?|aquatic plants?|submerged plants?|hydrophytes?|aquatic vegetation)\b"),
    ("shrubs", "vascular_plants", "multi_taxon", r"\b(shrubs?|bushes|shrubland\w*)\b"),
    ("wildflowers", "vascular_plants", "pollinators|multi_taxon", r"\b(wild ?flowers?|forbs?|flowering plants?)\b"),
    ("weeds", "vascular_plants", "multi_taxon", r"\b(weeds?|weedy)\b"),
    ("invasive plants", "vascular_plants", "multi_taxon",
     r"\b(invasive plants?|alien plants?|non-?native plants?|exotic plants?|naturali[sz]ed plants?|"
     r"plant invasions?|invasive (species|alien species))\b"),
    ("crops", "vascular_plants", "multi_taxon",
     r"\b(crops?|cultivars?|maize|corn|wheat|rice|soybeans?|barley|sorghum|millet|cassava|potato(es)?|"
     r"tomato(es)?|cotton|canola|rapeseed|oilseeds?|legumes?|beans?|coffee|cocoa|cacao|sugarcane|bananas?|"
     r"grapevines?|vineyards?|orchards?|apples?|citrus|olives?)\b"),
    ("seeds", "vascular_plants", "multi_taxon", r"\b(seeds?|seed banks?|germination|seedlings?)\b"),
    ("pollen", "vascular_plants", "pollinators|multi_taxon", r"\b(pollen|palyno\w*)\b"),
    ("medicinal plants", "vascular_plants", "multi_taxon", r"\b(medicinal plants?|ethnobotan\w*|herbal)\b"),
    ("herbarium", "vascular_plants", "bryophytes|fungi_lichens|algae_protists|multi_taxon",
     r"\b(herbari(a|um)|herbarium specimens?)\b"),
    # bryophytes
    ("bryophytes", "bryophytes", "vascular_plants|multi_taxon", None),
    ("mosses", "bryophytes", "vascular_plants|multi_taxon", r"\b(moss(es)?|musci|sphagn\w*|bryopsida|bryum)\b"),
    ("liverworts", "bryophytes", "vascular_plants|multi_taxon", r"\b(liverworts?|marchantio\w*|hepaticae|hepaticopsida)\b"),
    ("hornworts", "bryophytes", "vascular_plants|multi_taxon", r"\b(hornworts?|anthocerot\w*)\b"),
    # algae and protists
    ("algae", "algae_protists", "multi_taxon", None),
    ("seaweeds", "algae_protists", "multi_taxon",
     r"\b(seaweeds?|macroalga\w*|kelps?|rhodophyt\w*|red algae|brown algae|green algae|phaeophy\w*|fucus|"
     r"sargassum|ulva|laminaria|macrocystis)\b"),
    ("kelp", "algae_protists", "multi_taxon", r"\b(kelps?|laminaria\w*|macrocystis|ecklonia|nereocystis)\b"),
    ("phytoplankton", "algae_protists", "microorganisms|multi_taxon",
     r"\b(\w*phytoplankton|diatoms?|dinoflagellat\w*|coccolithophor\w*|cyanobacteri\w*|chlorophyll|"
     r"picoplankton|nanoplankton)\b"),
    ("diatoms", "algae_protists", "multi_taxon", r"\b(diatoms?|bacillariophy\w*)\b"),
    ("dinoflagellates", "algae_protists", "multi_taxon", r"\b(dinoflagellat\w*|dinophyc\w*|harmful algal blooms?)\b"),
    ("cyanobacteria", "algae_protists|microorganisms", "multi_taxon",
     r"\b(cyanobacteri\w*|blue-green algae|cyanophyt\w*|microcystis|prochlorococcus|synechococcus|trichodesmium)\b"),
    ("protists", "algae_protists", "multi_taxon",
     r"\b(protists?|protozoa\w*|ciliates?|amoeba\w*|foraminifer\w*|radiolaria\w*|flagellates?)\b"),
    ("foraminifera", "algae_protists", "multi_taxon", r"\b(foraminifer\w*|forams?)\b"),
    # fungi and lichens
    ("fungi", "fungi_lichens", "multi_taxon", None),
    ("fungus", "fungi_lichens", "multi_taxon", None),
    ("mushrooms", "fungi_lichens", "multi_taxon",
     r"\b(mushrooms?|macrofung\w*|toadstools?|agarics?|basidiocarps?|fruiting bod(y|ies)|sporocarps?)\b"),
    ("lichens", "fungi_lichens", "multi_taxon", r"\b(lichens?|lichen(ized|ised))\b"),
    ("mycorrhizal fungi", "fungi_lichens", "multi_taxon",
     r"\b(mycorrhiz\w*|arbuscular|ectomycorrhiz\w*|glomeromyc\w*)\b"),
    ("yeasts", "fungi_lichens|microorganisms", "multi_taxon", r"\b(yeasts?|saccharomyc\w*|candida)\b"),
    ("moulds", "fungi_lichens", "multi_taxon", r"\b(molds?|moulds?|aspergillus|penicillium)\b"),
    ("plant pathogens", "fungi_lichens|microorganisms|algae_protists", "multi_taxon",
     r"\b(plant pathogens?|phytopathogen\w*|plant diseases?|rusts?|blights?|mildews?|fusarium|phytophthora)\b"),
    # microorganisms
    ("bacteria", "microorganisms", "multi_taxon", r"\b(bacteri\w*|prokaryot\w*)\b"),
    ("microorganisms", "microorganisms", "multi_taxon", None),
    ("microbes", "microorganisms", "multi_taxon", None),
    ("archaea", "microorganisms", "multi_taxon", r"\b(archaea\w*|methanogens?)\b"),
    # pollinators and pollination
    ("pollinators", "pollinators", "bees|butterflies_moths", None),
    ("pollinator", "pollinators", "bees|butterflies_moths", None),
    ("pollination", "*", "",
     r"\b(pollinat\w*|flower visit\w*|plant-pollinator)\b"),
    # several groups and topics across groups
    ("biodiversity", "multi_taxon", "", None),
    ("species", "multi_taxon", "", None),
    ("wildlife", "multi_taxon", "", None),
    ("vertebrates", "mammals|birds|reptiles|amphibians|fishes", "multi_taxon", None),
    ("animals", "mammals|birds|reptiles|amphibians|fishes|bees|butterflies_moths|beetles|other_insects|arachnids|"
                "crustaceans|molluscs|cnidarians|other_invertebrates|pollinators", "multi_taxon", None),
    ("invasive species", "*", "",
     r"\b((?<!non-)(?<!non )(?<!minimally )(?<!minimally-)invasive(?! (sampling|samples?|methods?|techniques?|"
     r"procedures?|surgery|measurements?|tissue|monitoring))|biological invasions?|plant invasions?|alien species|"
     r"non-?native|exotic species|introduced species|naturali[sz]ed)\b"),
    ("endangered species", "*", "",
     r"\b(endangered|threatened|red list|iucn|conservation status|extinction risk|at-risk species)\b"),
    ("threatened species", "*", "",
     r"\b(endangered|threatened|red list|iucn|conservation status|extinction risk|at-risk species)\b"),
    ("endemic species", "*", "",
     r"\b(endemic(s|ity)?(?! (diseases?|infections?|malaria|transmission|areas? of (disease|infection)))|endemism)\b"),
    ("migratory species", "*", "",
     r"\b(migratory (species|birds?|fish(es)?|animals?|bats?|insects?|butterfl(y|ies)|moths?|locusts?|routes?|"
     r"populations?|behaviou?r)|(animal|bird|fish|insect|butterfly|seasonal|spring|autumn|fall) migrations?|"
     r"migration (routes?|corridors?|tracking|timing|phenology)|flyways?|stopovers?)\b"),
    ("wildlife trade", "*", "", r"\b(wildlife trade|trade in wildlife|(?-i:CITES)|bushmeat|illegal trade)\b"),
]

# single species named by common and scientific names: searched in the text only
SPECIES = [
    ("monarch", "Danaus plexippus|monarch butterfl"),
    ("monarch butterfly", "Danaus plexippus|monarch butterfl"),
    ("danaus plexippus", "Danaus plexippus|monarch butterfl"),
]


def main(pkg: str) -> None:
    out = pathlib.Path(pkg) / "inst" / "extdata" / "groups.csv"
    seen = set()
    rows = []
    for alias, group, related, narrow in ROWS:
        if alias in seen:
            raise SystemExit(f"duplicate alias: {alias}")
        seen.add(alias)
        if narrow:
            re.compile(narrow.replace("(?-i:", "(?:"))
        rows.append([alias, group, related or "", "", narrow or ""])
    for alias, pattern in SPECIES:
        if alias in seen:
            raise SystemExit(f"duplicate alias: {alias}")
        seen.add(alias)
        rows.append([alias, "", "", pattern, ""])
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["alias", "group", "related", "pattern", "narrow"])
        w.writerows(rows)
    print(f"{out}: {len(rows)} names")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
