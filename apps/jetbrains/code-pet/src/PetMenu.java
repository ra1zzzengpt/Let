package dev.let.codepet;

import java.awt.BorderLayout;
import java.awt.Font;
import java.awt.GridLayout;
import javax.swing.BorderFactory;
import javax.swing.BoxLayout;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JComponent;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JSeparator;
import javax.swing.SwingConstants;

/** A small keyboard-navigable roster. Use the IDE's native colors and controls. */
final class PetMenu extends JPanel {
    private final Runnable dismiss;
    private JComponent focus;

    PetMenu(Habitat home, Runnable dismiss) {
        this.dismiss = dismiss;
        setLayout(new BoxLayout(this, BoxLayout.Y_AXIS));
        setBorder(BorderFactory.createEmptyBorder(10, 12, 10, 12));
        var pets = home.pets();
        var header = new JPanel(new BorderLayout(24, 0));
        var title = new JLabel("Code Pet");
        title.setFont(title.getFont().deriveFont(Font.BOLD));
        header.add(title, BorderLayout.WEST);
        var reactions = new JCheckBox("React to IDE events", home.reactions());
        reactions.setToolTipText("Build, run, debug and commit reactions for this project");
        reactions.addActionListener(e -> home.setReactions(reactions.isSelected()));
        header.add(reactions, BorderLayout.CENTER);
        header.add(new JLabel(pets.size() + " / " + Habitat.LIMIT), BorderLayout.EAST);
        header.setBorder(BorderFactory.createEmptyBorder(0, 4, 8, 4));
        add(header);
        add(new JSeparator());
        for (Pet pet : pets) {
            var row = new JPanel(new BorderLayout(10, 0));
            var name = pet.species.label + " " + (pet.slot + 1);
            row.add(new JLabel(name, pet.species.icon(home.size * 2 / 3, pet.slot),
                    SwingConstants.LEADING), BorderLayout.WEST);
            var tools = new JPanel(new GridLayout(0, 4, 3, 2));
            tools.add(button("Call", pet::recall));
            tools.add(button(switch (pet.species) {
                case CODEX -> "Turbo";
                case DEEPSEEK -> "Dive";
                default -> "Slide";
            }, pet::slide));
            tools.add(button(pet.sleeping() ? "Wake" : "Nap", pet::toggleSleep));
            var remove = button("Remove", () -> home.remove(pet));
            remove.getAccessibleContext().setAccessibleName("Remove " + name);
            tools.add(remove);
            tools.add(button(pet.species == Species.CODEX ? "Charge" : "Coffee", pet::coffee));
            tools.add(button("Pizza", pet::pizza));
            tools.add(button("Vibe code", pet::code));
            if (pet.species == Species.CLAWD) {
                tools.add(button("Juggle", pet::juggle));
                tools.add(button("Fly", pet::fly));
                tools.add(button("Skate", pet::skate));
                tools.add(button("Read", pet::read));
                tools.add(button("Squint", pet::squint));
            } else if (pet.species == Species.DEEPSEEK) {
                tools.add(button("Spout", pet::spout));
                tools.add(button("Sonar", pet::sonar));
            }
            row.add(tools, BorderLayout.EAST);
            add(row);
        }
        if (!pets.isEmpty()) add(new JSeparator());
        var adopt = new JPanel(new GridLayout(1, 0, 4, 0));
        adopt.setBorder(BorderFactory.createEmptyBorder(8, 0, 0, 0));
        for (Species species : Species.values()) {
            var addPet = button("+ Add " + species.label, () -> home.add(species));
            addPet.setEnabled(pets.size() < Habitat.LIMIT);
            adopt.add(addPet);
        }
        add(adopt);
    }
    private JButton button(String name, Runnable action) {
        JButton button = new JButton(name);
        if (focus == null) focus = button;
        button.addActionListener(e -> { dismiss.run(); action.run(); });
        return button;
    }
    JComponent focusTarget() { return focus; }
}
