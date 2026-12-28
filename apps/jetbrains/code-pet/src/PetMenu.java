package dev.let.codepet;

import java.awt.BorderLayout;
import java.awt.Font;
import java.awt.GridLayout;
import javax.swing.BorderFactory;
import javax.swing.BoxLayout;
import javax.swing.JButton;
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
        header.add(new JLabel(pets.size() + " / " + Habitat.LIMIT), BorderLayout.EAST);
        header.setBorder(BorderFactory.createEmptyBorder(0, 4, 8, 4));
        add(header);
        add(new JSeparator());
        for (Pet pet : pets) {
            var row = new JPanel(new BorderLayout(10, 0));
            var name = pet.species.label + " " + (pet.slot + 1);
            row.add(new JLabel(name, pet.species.icon(home.size * 2 / 3, pet.slot),
                    SwingConstants.LEADING), BorderLayout.WEST);
            var tools = new JPanel(new GridLayout(2, 0, 3, 2));
            tools.add(button("Call", pet::recall));
            tools.add(button("Slide", pet::slide));
            tools.add(button(pet.sleeping() ? "Wake" : "Nap", pet::toggleSleep));
            var remove = button("Remove", () -> home.remove(pet));
            remove.getAccessibleContext().setAccessibleName("Remove " + name);
            tools.add(remove);
            tools.add(button("Coffee", pet::coffee));
            tools.add(button("Pizza", pet::pizza));
            tools.add(button("Vibe code", pet::code));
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
